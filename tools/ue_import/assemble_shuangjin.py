"""ARCH-021 · Shuangjin World Partition assembly. All coordinates in UE cm.

Run --compile <project>/Saved to publish rooms, scenes and district placements.
Run --plan <project>/Saved, then --prepare <project>/Saved in an isolated
worktree with UE closed. Keep the partition, its WorldDataLayers, minimap and
relocated HLOD layers; archive generated actors before replacing the city.
Execute on Template_Default, run PCGWorldPartitionBuilder with
-GenerateComponentEditingModeNormal=true -OneComponentAtATime=true
-IncludeGraphNames=PCG_Shuangjin_Foliage -AllowCommandletRendering, reopen L_Shuangjin
with -SJLock then -SJPreview in fresh processes, and --stitch <project>/Saved.
Use the same -SJCitySurfaces option as the import and materials passes. After
locking the partition, -SJHandoff records independent camera and route sweeps.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import random
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / 'tools/dcc')]
import shuangjin_common as sj
from shuangjin_street_levels import COURSES
import import_shuangjin_assets as batch
import shuangjin_framing as framing

MAP = '/Game/Maps/L_Shuangjin'
CITY = '/Game/Environment/Shuangjin/'
PCG = 'PCG_Shuangjin_Foliage'
TERRAIN = ROOT / 'Staging/Terrain'
STAGE = ROOT / 'Staging/City'
SEED = 108022
CELL = 3200  # broad-phase reservation grid only, not render batching
PREVIEWS = Path('Previews/ARCH-021')
SECTORS = ('NW', 'NE', 'SW', 'SE')
# Split at the eastern terrace and headland, not through both market axes.
# Keep facing stalls, dining edges and their stocked rooms in one draw pool.
SECTOR_CUT = (14400, 14600)
COMPONENTS_PER_OWNER = 48
SHELLS = ('ART-022', 'ART-025')
RECIPES = ('Scenes', 'Stalls')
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


def outdoor_recipes():
    return [r for family in RECIPES for r in sj.read_table(STAGE/f'Scenes/{family}.json')]


# Final visible + collision FBX foot survey against both H16 diagonals.
# (seed-local dx, dy, absolute bearing), except back stock in world cm.
# Independent T-TOOL-34 checks the entire rim, including shallow bevels.
PITCH_SURVEY = {
    'SCN_D3_22_Item_5': (0, 0, 651.1092),
    'SCN_D4_38_Item_0': (0, 0, 798.25),
    'SCN_D4_38_Item_4': (0, 0, 798.25),
    'SCN_D4_40_Item_1': (-42, -60, 1043.0),
    'SCN_D4_40_Item_5': (-27, 0, 1031.0),
    'SCN_D4_41_Item_0': (-9, 6, 1103.3167),
    'SCN_D4_41_Item_1': (-3, -2, 1102.7076),
    'SCN_D4_41_Item_5': (0, 0, 1102.0352),
    'SCN_D6_11_Item_1': (12, -6, 2288.932),
    'SCN_D6_12_Item_2': (0, 0, 2239.1381),
    'SCN_D6_12_Item_3': (0, 0, 2251.4234),
    'SCN_D6_16_Item_8': (2, -5, COURSES['SCN_D6_16']),
    'STL_D1_020_Item_0': (0, 0, 217.5048),
    'STL_D3_010_Stock_Item_0': (0, 48, 607.625),
    'STL_D3_020_Stock_Item_0': (-30, -24, 609.1875),
    'STL_D3_021_Item_0': (34, 0, 607.625),
    'STL_D3_021_Item_5': (25, 0, 607.625),
    'STL_D3_022_Stock_Item_0': (-66, -24, 641.2083),
    'STL_D3_023_Stock_Item_0': (0, 0, 648),
    'STL_D3_024_Stock_Item_0': (0, 0, 716.1471),
    'STL_D3_025_Stock_Item_0': (15, 0, 742.8298),
    'STL_D4_003_Stock_Item_0': (0, 0, 798.2344),
    'STL_D4_027_Stock_Item_0': (0, 60, 797.4688),
    'STL_D3_031_Stock_Item_0': (-16, -12, 649.406),
    'STL_D4_029_Stock_Item_0': (-7, 0, 764.3934),
    'STL_D4_051_Item_0': (-30, -27, 833.9818),
    'STL_D4_051_Item_1': (-15, 0, 833.0),
    'STL_D6_015_Stock_Item_0': (0, 27, 1848.4144),
}


def seat_pitch(row, catalog):
    for group, field in (('items', 'offsetCm'), ('backStock', 'locationCm')):
        moves, tops = {}, {}
        for item in row.get(group, ()):
            ident, parent = item['id'], item['supportId']
            xyz = item[field]
            if parent == 'Ground':
                if ident not in PITCH_SURVEY:
                    continue
                dx, dy, z = PITCH_SURVEY[ident]
                xyz[2] = z if group == 'backStock' else z-row['centerCm'][2]
                # The stepped shrine lane has room for a low offering chest
                # and a censer, and the teahouse return takes a small parcel.
                variants = {'SCN_D6_11_Item_1': 'SM_Trade_Freight_02',
                            'SCN_D6_12_Item_2': 'SM_Trade_Ritual_20',
                            'STL_D4_029_Stock_Item_0': 'SM_Trade_Goods_20'}
                item['variant'] = variants.get(ident, item['variant'])
                if item is row['items'][0]:
                    row['workAnchorCm'][2] = z
            elif parent in moves:
                dx, dy = moves[parent]
                xyz[2] = tops[parent]
            else:
                continue
            xyz[0] += dx
            xyz[1] += dy
            moves[ident] = dx, dy
            tops[ident] = xyz[2]+catalog[item['variant']]['spanCm'][2]
    primary = row['items'][0]
    if primary['id'] in PITCH_SURVEY and 'hubId' in row:
        center = sj.transform_cm(primary['offsetCm'],row['centerCm'],row['yawDeg'])
        w,d,h = catalog[primary['variant']]['spanCm']
        yaw = row['workYawDeg']
        if row['steamSource']:
            row['steamSourceCm'] = list(sj.transform_cm((-.1*w,-.22*d,104),center,yaw))
        if h>200:
            xs,ys,_ = zip(*(sj.transform_cm((i*w/2,j*d/2,0),center,yaw)
                            for i in (-1,1) for j in (-1,1)))
            row['resolvedCanopyBoxCm'] = [min(xs),min(ys),center[2]+h-60,max(xs),max(ys),center[2]+h]


class CityPlan(batch.Plan):
    def floor_fixture(self, space, variant, door, furnishings, fixture_yaw=0):
        # Changed trade purposes shift the global lamp/hearth cycle. Retain
        # the issued variant elsewhere, still solving its bay against furniture.
        if self.layout['DistrictById'][space['id']] != 3:
            if not hasattr(self, '_issued_lights'):
                self._issued_lights = {
                    row['id']: row['variant'] for d in (1, 2, 4, 5, 6)
                    for row in sj.read_table(STAGE/f'Placement_D{d}.json')
                    if row['id'].endswith('_Light')
                }
            if self._issued_lights[space['id']+'_Light'] != variant:
                return None
        return super().floor_fixture(space, variant, door, furnishings, fixture_yaw)

    def buildings(self, grade):
        super().buildings(grade)
        # Keep the authored guild and assay plaques as the sole trade marks.
        for number in (40, 55, 56):
            sign = self.rows.pop(f'BLD_D3_{number:03}_Sign')
            self.districts[3].remove(sign)

    def dressing(self):
        super().dressing()
        # The rebuilt D4 slab is at 727 cm on both the visible and UBX faces.
        tea = self.rows['NightMarket_Tea']
        rise = 727 - tea['locationCm'][2]
        tea['offsetCm'][2] += rise
        tea['locationCm'][2] = 727
        for item in self.rows.values():
            if item['supportId'] == tea['id']:
                item['locationCm'][2] += rise


def district_rooms(layout, catalog, room_overrides):
    """Issue the expanded census using the DCC templates and physical validators."""
    from build_shuangjin_interiors import (PURPOSES, apply_task, envelope, issue, overlaps, template, validate)
    lots = {l['id']:l for l in layout['Lots'] if l['kind']!='OpenAir'}
    presets = {(p,l):template(p,l) for p in PURPOSES for l in 'ABCD'}
    counts,signatures,placed = Counter(),set(),set()
    occupied = defaultdict(list)
    base_modular_caps = {1: 53, 2: 81, 3: 36, 4: 52, 5: 92, 6: 19}
    for s in layout['Spaces']:
        lot = lots[s['buildingId']]
        d = layout['DistrictById'][s['id']]
        layout_id = s['layout'] if lot['kind']=='Modular' else 'ABCD'[s['floor']%4]
        preset = presets[s['purpose'],layout_id]
        additive = lot['kind'] == 'Modular' and int(lot['id'][-3:]) > base_modular_caps[d]
        if not additive:
            app = issue(preset,s,lot,(counts,signatures),catalog,None)
            if s['id'] in room_overrides:
                app = issue(preset,s,lot,(counts,signatures),catalog,room_overrides)
        else:
            app = issue(preset,s,lot,(counts,signatures),catalog,room_overrides)
        items = apply_task(preset,app)
        validate(items,s,catalog,lot)
        for obj in items:
            box = [v+s['anchorCm'][i%3] for i,v in enumerate(envelope(obj,catalog))]
            if any(overlaps(box,other) for other in occupied[lot['id']]):
                raise ValueError(f"{s['id']}: inter-room intersection")
            occupied[lot['id']].append(box)
        placed.update(o['variant'] for o in items if o['id']!='TradeLamp')
        preset['applications'].append(app)
    fronts = {s['buildingId'] for s in layout['Spaces'] if s['hasOpenFrontCounter']}
    if (len(occupied)!=440 or occupied.keys()!=lots.keys() or len(fronts)!=173
            or fronts!={key for key,lot in lots.items() if lot['apertureKind']=='OpenStorefront'}):
        raise ValueError('Expected 440 furnished buildings and 173 open commercial bays')
    required = {key for key,row in catalog.items() if row['artId'] in ('ART-026','ART-030')}
    if placed!=required or not all(counts[p['id']] for p in presets.values()):
        raise ValueError(f'Incomplete assignments: {sorted(required-placed)}')
    return list(presets.values())


def district_plans(layout, catalog, heights, resolve):
    """Reserve pitches in city order, checking the new totals before back-stock fitting."""
    import shuangjin_street_levels as street
    from build_shuangjin_scenes import (
        BAZAAR_PITCHES, BAZAAR_SHADES, back_stock, box, extract_hook_bearing_overrides,
        pitch_levels, reservations, validate,
    )
    import regions.shuangjin as sj_hooks
    lots,links,connectives = ({r['id']:r for r in layout[k]} for k in ('Lots','Links','Connectives'))
    hook_specs = sj_hooks.collect_stall_and_scene_specs(layout, heights)
    bearing_overrides, overridden_ids = extract_hook_bearing_overrides(hook_specs)
    context = catalog,lots,links,connectives,layout['DistrictById'],heights,hook_specs
    space = reservations(layout,catalog)
    # The assembly also checks these extra feet against all published
    # pitches. Reserve them here before choosing any work area.
    half = catalog['SM_Conn_OverheadSpan_02']['spanCm'][1]/2-14
    for key,_,x,_ in BAZAAR_SHADES:
        part = next(r for r in layout['Connectives'] if r['id']==key)
        v = part['centerCm'][1]
        for y in (v-half,v+half):
            space.add(box((x,y),48,46,0))
    stalls = []
    for seed in layout['Stalls']:
        stall = resolve(seed,context,space)
        # The second row belongs to the cart. Reserve it before fitting
        # the next pitch so the eastern crossing keeps its existing aisle.
        if stall['id'] in BAZAAR_PITCHES:
            back_stock([stall],links,space,catalog,heights,hook_specs,bearing_overrides,overridden_ids)
        stalls.append(stall)
    scenes = [resolve(s,context,space) for s in layout['Scenes']]
    for rows,expected in ((stalls,(46,112,32,52,28,20)),(scenes,(36,63,36,41,50,24))):
        counts = Counter(r['district'] for r in rows)
        if tuple(counts[i] for i in range(1,7))!=expected:
            raise ValueError('district coverage mismatch')
    if len({s['hubId'] for s in stalls})!=16 or len({s['task'] for s in scenes})!=250:
        raise ValueError('hub or scene coverage mismatch')
    validate(stalls+scenes,catalog,bearing_overrides=bearing_overrides,overridden_ids=overridden_ids)
    back_stock([r for r in stalls if r['id'] not in BAZAAR_PITCHES]+scenes,links,space,catalog,heights,hook_specs,bearing_overrides,overridden_ids)
    # A backing strip can disappear if a neighbouring pitch moves. Reject
    # any orphaned survey, including ones seated directly on the flags,
    # while allowing non-protected relocated stalls across D1-D6 to omit backStock.
    selected = set(street.DIRECT) | set(street.COURSES)
    found = {r['id'] for r in scenes+stalls}
    for row in scenes+stalls:
        key = row['id']+'_Stock'
        if key in selected and row.get('backStock'):
            found.add(key)
            bearings = pitch_levels(key,row['backStock'],None,bearing_overrides=bearing_overrides,overridden_ids=overridden_ids)
            for item in row['backStock']:
                if item['id'] in bearings and item['locationCm'][2]!=bearings[item['id']]:
                    raise ValueError(f'{key}: detached stock')
    unresolved = {
        k for k in (selected - found)
        if not (k.startswith('STL_D') and k.endswith('_Stock') and k not in street.PROTECTED_ALL)
    }
    if unresolved or street.DIRECT.keys() & street.COURSES.keys():
        raise ValueError('Unresolved or duplicate pitch survey')
    return scenes+stalls


def compile_city(saved):
    """Publish all districts together, with the DCC validators and placement replay intact."""
    from unittest.mock import patch
    import build_shuangjin_interiors as interiors
    import build_shuangjin_scenes as scenes
    import regions.shuangjin as registry

    layout, catalog = sj.load_layout(), sj.load_catalog()
    specs = registry.collect_room_specs(layout)
    def furnish(key, item_id, **fields):
        space = next(s for s in layout['Spaces'] if s['id'] == key)
        lot = next(l for l in layout['Lots'] if l['id'] == space['buildingId'])
        recipe = specs[key]
        items = recipe(space, lot, catalog) if callable(recipe) else recipe
        require(any(i['id']==item_id for i in items), key+' missing '+item_id)
        specs[key] = [dict(i, **fields) if i['id']==item_id else i for i in items]

    # Restore the folded bolt on a new wharf bench. Separate the keepsake
    # from the ceramic LastTask added by the D5 site hook after room issue.
    furnish('BLD_D1_054_Sp_01', 'Sewing1', variant='SM_Trace_Textile_24')
    furnish('BLD_D5_031_Sp_01', 'Keepsake', offsetCm=[204,-34,78])
    presets = district_rooms(layout, catalog, specs)
    sj.write_table(interiors.ROOMS, presets)
    interiors.assignments.cache_clear()
    require(len(interiors.assignments()) == 844, 'Incomplete room readback')
    resolve = scenes.resolve
    fit = scenes.fit

    def rounded_fit(seed, *args, **kwargs):
        anchor, yaw, lane = fit(seed, *args, **kwargs)
        # The integer anchor rounded the guild cart's 220 cm aisle into
        # the adjacent plinth reservation. Round east before placing stock.
        if seed['id'] == 'STL_D3_024' and anchor[:2] == [9826, -20272]:
            anchor[0] += 1
        return anchor, yaw, lane

    def supported_pitch(seed, context, reservations):
        # Seed-space round trips at fractional slab heights can move a cup
        # by an ulp. Publish each child from its parent's exact local top.
        row = resolve(seed, context, reservations)
        tops = {}
        for item in row['items']:
            xyz = item['offsetCm']
            if item['supportId'] != 'Ground':
                top = tops[item['supportId']]
                require(abs(xyz[2]-top) < 1e-9, item['id']+' off support')
                xyz[2] = top
            tops[item['id']] = xyz[2] + catalog[item['variant']]['spanCm'][2]
        return row

    with patch.object(scenes, 'fit', rounded_fit):
        recipes = district_plans(layout, catalog, scenes.terrain(), supported_pitch)
    for row in recipes:
        seat_pitch(row,catalog)
    for family in RECIPES:
        records = [r for r in recipes if ('hubId' in r) == (family == 'Stalls')]
        path = STAGE/f'Scenes/{family}.json'
        sj.write_table(path,records)
        require(sj.read_table(path)==sorted(records,key=lambda r:r['id']),family+' readback mismatch')
    write = sj.write_table

    def publish(path, records):
        if path.stem == 'Placement_D3':
            return write(path, records)
        require(sj.read_table(path) == sorted(records, key=lambda r: r['id']),
                path.stem+' placement drift')
        return len(sj.read_json(path)['parts'])

    with patch.object(batch, 'Plan', CityPlan), patch.object(sj, 'write_table', publish):
        batch.resolve_plan()


def check_outdoor(layout, rows, catalog):
    """Reconcile the published seed-relative items with absolute ARCH-008 anchors."""
    from build_shuangjin_scenes import (
        box,
        extract_hook_bearing_overrides,
        pitch_levels,
        reservations as pitch_reservations,
        validate,
    )
    from regions.shuangjin import collect_stall_and_scene_specs
    recipes = outdoor_recipes()
    hook_specs = collect_stall_and_scene_specs(layout, None)
    bearing_overrides, overridden_ids = extract_hook_bearing_overrides(hook_specs)
    for recipe in recipes:
        roots = [i['id'] for i in recipe['items'] if i['supportId']=='Ground']
        if PITCH_SURVEY.keys().isdisjoint(roots):
            continue
        key = recipe['id']
        levels = pitch_levels(key,recipe['items'],recipe['workAnchorCm'][2],bearing_overrides,overridden_ids)
        bearing_overrides[key] = tuple(PITCH_SURVEY[i][2] if i in PITCH_SURVEY else levels[i] for i in roots)
    validate(recipes, catalog, bearing_overrides=bearing_overrides, overridden_ids=overridden_ids)
    static = pitch_reservations(layout,catalog)
    steam = canopies = 0
    ids = set()
    for recipe in recipes:
        key = recipe['id']
        width,depth = recipe['apronCm']
        yaw,lane = recipe['workYawDeg'],recipe['walkLaneClearCm']
        center = sj.transform_cm((0,-depth-lane/2,0),recipe['workAnchorCm'],yaw)
        require(lane>=200 and not static.blocked(box(center,width,lane,yaw),aisle=True),
                key+' obstructed published aisle')
        for item in recipe['items']+recipe.get('backStock',[]):
            placed = rows[item['id']]
            ids.add(item['id'])
            require(placed['ownerId'] == key and placed['variant'] == item['variant'], key+' misplaced item')
        primary, = [rows[i['id']] for i in recipe['items'] if i['layer']=='Primary']
        if 'hubId' not in recipe:
            continue
        x,y,z = primary['locationCm']
        w,d,h = catalog[primary['variant']]['spanCm']
        yaw = primary['yawDeg']
        require(bool(recipe['steamSource']) == ('steamSourceCm' in recipe) == ('steamSourceCm' in primary),
                key+' steam flag')
        if recipe['steamSource']:
            bowl = sj.transform_cm((-.1*w,-.22*d,104), (x,y,z), yaw)
            require(primary['steamSourceCm'] == recipe['steamSourceCm'] and
                    math.dist(bowl, recipe['steamSourceCm']) <= 2, key+' detached steam')
            steam += 1
        require((h > 200) == ('resolvedCanopyBoxCm' in recipe), key+' canopy flag')
        if h > 200:
            corners = [sj.transform_cm((i*w/2,j*d/2,0), (x,y,z), yaw) for i in (-1,1) for j in (-1,1)]
            xs,ys,_ = zip(*corners)
            canopy = (min(xs),min(ys),z+h-60,max(xs),max(ys),z+h)
            require(all(abs(a-b) <= 2 for a,b in zip(canopy,recipe['resolvedCanopyBoxCm'],strict=True)),
                    key+' detached canopy')
            canopies += 1
    expected = (sum(r['steamSource'] for r in layout['Stalls']),
                sum(catalog[r['design']]['spanCm'][2]>200 for r in layout['Stalls']))
    require((steam,canopies) == expected == (64,140) and len(ids) == sum(
        len(r['items'])+len(r.get('backStock',())) for r in recipes),
            f'Incomplete market recipes: steam={steam} canopies={canopies}')
    print(f'SJ022: {len(recipes)} recipes, {len(ids)} items, {steam} steam sources, {canopies} canopies, '
          f'min lane {min(r["walkLaneClearCm"] for r in recipes)} cm')


def placements(layout, catalog):
    """Authenticate all pages and replay the ARCH-009 scene and stall plan once."""
    batch.check_placements(catalog)
    result = {}
    for d in range(1, 7):
        result.update((r['id'], r) for r in sj.read_table(STAGE/f'Placement_D{d}.json'))
    expected = CityPlan(layout, catalog)
    expected.infrastructure()
    samples = {tuple(r['locationCm'][:2]): r['terrainCm'] for r in result.values() if 'seatBoxCm' in r}
    expected.buildings(lambda x, y: samples[x, y])
    expected.dressing()
    # atan2 can differ by one ulp between libc and the Windows editor.
    for key, row in result.items():
        replay = expected.rows[key]
        require(abs(replay['yawDeg'] - row['yawDeg']) < 1e-8, key+' stale placement yaw')
        replay['yawDeg'] = row['yawDeg']
    require(digest(result) == digest(expected.rows), 'Stale placement transforms: rerun ARCH-009 --resolve-plan')
    check_outdoor(layout, result, catalog)
    return result


DRY_MASK_BOUNDS = (-26400.0, -28800.0, 24800.0, 28800.0)
_CACHED_COVER_BOXES = None


def _normalize_cover_boxes(cover_boxes):
    global _CACHED_COVER_BOXES
    if cover_boxes is None:
        if _CACHED_COVER_BOXES is None:
            _CACHED_COVER_BOXES = tuple(tuple(float(v) for v in c['boxCm']) for c in sj.load_layout()['Cover'])
        return _CACHED_COVER_BOXES
    return tuple(
        tuple(float(v) for v in (c['boxCm'] if isinstance(c, dict) else c))
        for c in cover_boxes
    )


def sample_dry_mask(location_cm, dry_mask, bounds=DRY_MASK_BOUNDS):
    """Sample 2048x2048 T_Shuangjin_Mask_InteriorDry (exact parity with T-ENG-25 FMurimDryMaskSamplerT25)."""
    height, width = dry_mask.shape[:2]
    x, y, z = (float(v) for v in location_cm)
    probe_z = z + 10.0
    bx0, by0, bx1, by1 = bounds
    u = (x - bx0) / (bx1 - bx0)
    v = (y - by0) / (by1 - by0)
    if u < 0.0 or u > 1.0 or v < 0.0 or v > 1.0:
        return False
    col = min(width - 1, max(0, math.floor(u * width)))
    row = min(height - 1, max(0, math.floor(v * height)))
    r = int(dry_mask[row, col, 0])
    g = int(dry_mask[row, col, 1])
    b = int(dry_mask[row, col, 2])
    roof_elev_cm = (g * 256.0 + b) * (6000.0 / 65535.0)
    return (r >= 128) and (probe_z <= (roof_elev_cm - 20.0))


def oracle_sheltered(location_cm, cover_boxes, *, variant='', dry_mask=None):
    """Independent per-instance roof oracle matching T-ENG-25 ExactOracleSheltered.

    Never determines exposure from a model prefix or first instance; always
    checks the exposed Signal Tower interior exclusion and actual cover.
    """
    if variant == 'SM_Landmark_SignalTower_Int':
        return False
    x, y, z = (float(v) for v in location_cm)
    probe_z = z + 10.0
    sheltered = any(
        b[0] <= x <= b[3] and b[1] <= y <= b[4] and b[2] <= probe_z <= (b[5] - 20.0)
        for b in cover_boxes
    )
    if dry_mask is not None:
        return sheltered and sample_dry_mask(location_cm, dry_mask)
    return sheltered


def effective_sheltered(item, cover_boxes, *, dry_mask=None):
    """Resolve per-instance exposure for HISM pool splitting."""
    if item.get('layer') == 'Rebate':
        return bool(item['shelteredInterior'])
    return oracle_sheltered(item['locationCm'], cover_boxes, variant=item['variant'], dry_mask=dry_mask)


def ground_probe_ranges(rows, catalog, places, area="D6"):
    """Compare each grounded render sole and UBX foot to the actual district street and H16."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from city_surface import contacts, height_map, street_surface, sample
    require(height_map(ROOT) is not None and street_surface(ROOT, area) is not None,
            area+' missing support surfaces')
    feet = {}
    for key, place in sorted(places.items()):
        for i, item in enumerate(place.get('items', ())):
            row = rows[f'{key}_Item_{i}']
            if row['supportId'] not in ('Ground', 'Street_'+area):
                continue
            name = row['variant']
            require(name == item['object'], row['id']+' changed object')
            if name not in feet:
                stock = catalog[name]
                feet[name] = contacts(name, stock, ROOT, batch)
            probes = [sj.transform_cm(p, row['locationCm'], row['yawDeg']) for p in feet[name]]
            errors = [z-sample(x,y,z,ROOT,area) for x,y,z in probes]
            yield row['id'], len(errors), min(errors), max(errors)


def groups(rows, catalog):
    # A HISM never crosses a dry/exposed CPD[3] boundary. Chunk the *owners*,
    # not a mesh pool: adding hundreds of subobjects to one actor is quadratic.
    sectors = defaultdict(lambda: defaultdict(list))
    for item in rows.values():
        mesh = item['variant']
        stock = catalog[mesh]
        if item['layer'] in ('Vessel', 'Door') or stock['artId'] in (*SHELLS, 'ART-021'):
            continue
        x, y, _ = item['locationCm']
        sector = ('N' if y < SECTOR_CUT[1] else 'S') + ('W' if x < SECTOR_CUT[0] else 'E')
        key = (mesh, item['materialClass'], item['shelteredInterior'], stock['collision'])
        sectors[sector, item['layer']=='Rebate'][key].append(item)
    for (sector, trim), bins in sorted(sectors.items()):
        for index, (key, items) in enumerate(sorted(bins.items())):
            part, slot = divmod(index, COMPONENTS_PER_OWNER)
            owner = f'SJSector_{sector}_{part:02}' + ('_Fit' if trim else '')
            yield sector, owner, f'SJBatch_{slot}', key, sorted(items, key=lambda r:r['id'])


def mappings(rows, catalog):
    for _, owner, component, _, items in groups(rows, catalog):
        for i, row in enumerate(items):
            yield dict(id=row['id'], actor=owner, component=component, instance=i)
    for key, row in rows.items():
        if row['layer'] == 'Door':
            yield dict(id=key, actor=key, component='PrimaryLeafMesh', instance=None)
        elif row['layer'] == 'Vessel':
            yield dict(id=key, actor=key, component='HullMeshComponent', instance=None)
        elif catalog[row['variant']]['artId'] in (*SHELLS, 'ART-021'):
            yield dict(id=key, actor=key, component='StaticMeshComponent', instance=None)


def checked_height(rows, layout):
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
    require(len(seats)==layout['BuildingsIndex']['openAirStructureCount']==5, 'Incomplete OpenAir seats')
    for row in seats:
        x,y,_ = row['locationCm']
        grade = (int(height[504+round(y/100),504+round(x/100)])-32768)*100/128
        require(round(grade,3) == row['terrainCm'], row['id']+' stale pad elevation')
        west,north,east,south,z = row['seatBoxCm']
        require(layout['DistrictById'][row['id']] in (1,2) and -10 <= row['locationCm'][2] <= 35,
                row['id']+' inland shed')
        # The footprint half-spans in the placement table are longitudinal
        # and transverse. D1 sheds sit cross-quay (90 degrees), D2 along it.
        corners = [sj.transform_cm((u-x,v-y,0), (x,y,0), row['yawDeg'])
                   for u in (west,east) for v in (north,south)]
        xs,ys,_ = zip(*corners)
        west,north,east,south = min(xs),min(ys),max(xs),max(ys)
        # Include every vertex of intersected triangles, not just texel centres.
        left,right = 504+math.floor(west/100), 504+math.ceil(east/100)
        top,bottom = 504+math.floor(north/100), 504+math.ceil(south/100)
        patch = height[top:bottom+1,left:right+1]
        require(not row['padCutCm'] and patch.max() <= 32768+math.floor(z*128/100), row['id']+' pad obstructed')
    print(f'SJ022 Landscape: {len(seats)} open works, 0 pad cuts, 0 exterior collar deltas')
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


def lantern_cleat(lot,kit,end):
    """Fit a D4 stay to real timber on the upper storey or to a hip finial."""
    origin,yaw = lot['centerCm'],lot['yawDeg']
    x,_,z = sj.local_cm(end,origin,yaw)
    half,front = lot['footprintCm'][1]
    n = int(lot['design'][-2:])
    if n in (1,2):
        # The single-storey eave is below the last lantern. Come
        # down onto the neck of the finial, clear of the tiles.
        neck = half*(1-sj.KIT_HIPS[n-1])
        target = (math.copysign(neck,x),-5,kit['boundsCm'][5]-7)
    else:
        height = min(640,z+28)
        if n<8:
            # Four outer round columns of the walk-out gallery.
            u = min((119,half-25),key=lambda a:abs(a-abs(x)))
            target = (math.copysign(u,x),front-28,height)
        elif n!=9 and x>0:
            # On an L plan the eastern post stands back from the
            # street by the full depth of the court.
            depth = 296 if n==8 else 238
            target = (half-16,front+depth+9,height)
        else:
            # Short, two-light wall on the leading face of the wing.
            left,right = (165,half) if n==9 and x>0 else (-half,-129)
            u = min((left+6,(left+right)/2,right-6),key=lambda a:abs(a-x))
            target = (u,front+8,height)
    hook = sj.transform_cm(target,origin,yaw)
    if n in (1,2):
        return hook
    # End just inside the timber, at the face toward the street.
    reach = math.dist(end,hook)
    return [p+(q-p)*6/max(12,reach) for p,q in zip(hook,end)]


def garland_ties(layout,rows,catalog,height):
    """Fit the two authored suspension sockets to eaves or a curbside mast.

    The v3 fixture centres and yaw are immutable. A lane can be wider than
    the gap to a covered return, or have no facing facade at all on the quay.
    Keep every foot outside the authored street, stall, door and approach OBBs.
    """
    from build_shuangjin_scenes import box, reservations as pitch_reservations
    space = pitch_reservations(layout,catalog)
    for recipe in outdoor_recipes():
        width,depth = recipe['apronCm']
        depth += recipe['walkLaneClearCm']
        center = sj.transform_cm((0,-depth/2,0),recipe['workAnchorCm'],recipe['workYawDeg'])
        space.add(box(center,width+4,depth+4,recipe['workYawDeg']))
        for item in recipe.get('backStock',()):
            w,d,_ = catalog[item['variant']]['spanCm']
            space.add(box(item['locationCm'],w+4,d+4,recipe['workYawDeg']+item['yawDeg']))
    for row in rows.values():
        if row['id'].startswith('Bazaar_Shade_'):
            half = catalog[row['variant']]['spanCm'][1]/2-14
            for side in (-1,1):
                foot = sj.transform_cm((0,side*half,0),row['locationCm'],row['yawDeg'])
                bearing = box(foot,34,34,0)
                require(not space.blocked(bearing),row['id']+' overlaps an aisle or cart')
                space.add(bearing)
    anchors = []
    mounts = {}
    for lot in layout['Lots']:
        if lot['kind']!='Modular':
            continue
        left,front = lot['footprintCm'][0]
        floors = sum(k.startswith('Floor_') for k in catalog[lot['design']]['sockets'])
        for x in (left+26,0,-left-26):
            for z in range(340,floors*360,360):
                p = sj.transform_cm((x,front+5,z),lot['centerCm'],lot['yawDeg'])
                anchors.append(p)
                if lot['design'].startswith('SM_Kit_D4_'):
                    mounts[tuple(p)] = lot
    for row in rows.values():
        stock = catalog[row['variant']]
        if stock['category']!='LanternGarland':
            continue
        for side,offset in sorted(stock['sockets'].items()):
            end = sj.transform_cm(offset,row['locationCm'],row['yawDeg'])
            sign = 1 if offset[0]>0 else -1
            def outward(p):
                return sign*sj.local_cm(p,end,row['yawDeg'])[0] >= -45
            # Some sockets tuck behind a fascia. In that case the cleat can
            # sit back towards the road, on the underside of that same eave.
            nearby = [p for p in anchors if abs(p[2]-end[2])<=275 and math.dist(p,end)<=1800
                      and (math.dist(p,end)<=320 or outward(p))]
            nearest = min(nearby,key=lambda p:math.dist(p,end),default=None)
            # These two strings end above the roof. Reaching down to the
            # entrance beam would take the stay right through the tiles.
            # Lash it around the neck of the nearer ridge finial instead.
            tie = sj.LANTERN_RIDGES.get(row['id'])
            if tie and side==tie[0]:
                _,owner,hand = tie
                post = rows[owner]
                kit = catalog[post['variant']]
                hip = sj.KIT_HIPS[int(post['variant'][-2:])-1]
                half = kit['boundsCm'][3]-sj.kit_side_reach(post['variant'],kit['typology'])
                neck = (hand*half*(1-hip),-5,kit['boundsCm'][5]-7)
                nearest = sj.transform_cm(neck,post['locationCm'],post['yawDeg'])
            foot = None
            if nearest is None or math.dist(nearest,end)>375:
                for reach in (38,80,135,205,295,410,565,715):
                    for along in (0,75,-75,160,-160,255,-255,365,-365):
                        x,y,_ = sj.transform_cm((sign*reach,along,0),end,row['yawDeg'])
                        floor = grade(height,x,y)
                        if not 40<floor<end[2]-335 or space.blocked(box((x,y),54,54,0)):
                            continue
                        foot = [x,y,round(floor-16,2)]
                        nearest = [x,y,end[2]+24]
                        space.add(box(foot,70,70,0))
                        break
                    if foot:
                        break
            if nearest is None:
                # Quay ends above navigable water have no ground for a post.
                # Carry the stay to the opposite bank, never plant in the canal.
                candidates = [p for p in anchors if outward(p) and abs(p[2]-end[2])<=300]
                nearest = min(candidates,key=lambda p:math.dist(p,end),default=None)
            if not foot and nearest and row['id'].startswith('LNK_D4_'):
                lot = mounts.get(tuple(nearest))
                if lot:
                    nearest = lantern_cleat(lot,catalog[lot['design']],end)
            require(nearest is not None and math.dist(nearest,end)<=3600,row['id']+' unsupported '+side)
            yield dict(id=row['id']+'_'+side,end=end,anchor=nearest,foot=foot)


def reservations(layout, rows, catalog, ties):
    exclude = Exclusions()
    for tie in ties:
        if tie['foot']:
            exclude.add([tie['foot']],28)
    for r in layout['Links']:
        if r['kind'] == 'canal':
            # Reserve the navigable centre, not the shallow planting margins.
            for a,b in zip(r['pointsCm'], r['pointsCm'][1:]):
                count = math.ceil(math.dist(a,b)/100)
                for i in range(count+1):
                    exclude.add([[p+(q-p)*i/count for p,q in zip(a,b)]], 250)
            continue
        for a,b in zip(r['pointsCm'],r['pointsCm'][1:]):
            exclude.add((a,b), r['widthCm']/2 + 28, sightline=r['kind'] in
                        ('street','quay','alley','stair','stair_street','gallery','bridge','landing'))
    for r in layout['Cover']:
        exclude.add((r['boxCm'][:2],r['boxCm'][3:5]), 28)
    for door in layout['Doors']:
        rule = layout['DoorsIndex']['variants'][door['variant']]
        exclude.add([door['locationCm']], rule['clearWidthCm'] + rule['slideDistanceCm'] + 46)
        if door['buildingId']=='LM_HarborShrine' and door['from'].startswith('PUB_'):
            # The public portal is on the opposite side from Pilgrim Stairway.
            # Keep rocks and crowns out of the sanctuary-to-beacon reveal too.
            exclude.add([sj.transform_cm((x,y,0),door['locationCm'],door['yawDeg'])
                         for x in (-1100,1100) for y in (0,-2900)],sightline=True)
    for r in layout['Berths']:
        exclude.add((r['centerCm'],r['shoreACm'],r['shoreBCm']), 70)
    for recipe in outdoor_recipes():
        width,depth = recipe['apronCm']
        lane = recipe['walkLaneClearCm']
        exclude.add([sj.transform_cm((x,y,0),recipe['workAnchorCm'],recipe['workYawDeg'])
                     for x in (-width/2,width/2) for y in (-depth-lane,0)], 28)
        exclude.add((recipe['approachCm'],recipe['viewCm'],recipe['targetCm']), 100, sightline=True)
        if 'resolvedCanopyBoxCm' in recipe:
            box = recipe['resolvedCanopyBoxCm']
            exclude.add((box[:2],box[3:5]), 28)
        if 'steamSourceCm' in recipe:
            exclude.add([recipe['steamSourceCm']], 55, sightline=True)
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
    """Use the same nearest, vertex-centred exclusion raster as ARCH-004."""
    import numpy as np
    from PIL import Image
    with Image.open(TERRAIN/'T_Shuangjin_Mask_PavingExclude.png') as mask:
        require(mask.mode=='L' and mask.size==(1009,1009), 'Invalid paving exclusion')
        field = np.array(mask)
    require(set(np.unique(field)) == {0,255}, 'Paving exclusion must be binary')
    return field != 0


def planting(layout, rows, catalog, height, ties):
    exclude = reservations(layout, rows, catalog, ties)
    import numpy as np
    from scipy.ndimage import distance_transform_edt
    paved = paving_mask()
    clearance = distance_transform_edt(~paved)*100
    shore = distance_transform_edt(height>32768)
    # The curb and planted soil are one assembly, so seat the root at the
    # actual soil plane, never at the raw landscape under a dressed plaza.
    woody = Exclusions()
    pits = [r['id'] for r in layout['Connectives'] if r['treePitBoundsCm']] + ['SouthCanal_Pit']
    for i,ident in enumerate(pits):
        pit = rows[ident]
        x,y,z = pit['locationCm']
        require(not paved[504+round(y/100),504+round(x/100)],ident+' paved tree bed')
        key = 'Tree_Deciduous_03' if ident=='SouthCanal_Pit' else f'Tree_Deciduous_{1+i%3:02}'
        soil = z+catalog[pit['variant']]['spanCm'][2]-13
        woody.add([(x,y)], 280)
        yield dict(id='Pit_'+ident,family=key,point=[x,y,soil-4,pit['yawDeg']])
    # Root small stands inside the two 4 x 8 m beds and reserve them before
    # general scatter. Two offset fans leave the round opening unobstructed.
    for ident,(u,v) in sj.MOON_BEDS.items():
        require(not paved[504+v:512+v,504+u:508+u].any(),ident+' paved bamboo bed')
        for i,(dx,dy,yaw) in enumerate(((1,1,38),(2,6,213)),1):
            x,y = 100*(u+dx),100*(v+dy)
            woody.add([(x,y)],220)
            yield dict(id=f'{ident}_Grove{i}',family=f'Bamboo_Grove_{i:02}',
                       point=[x,y,round(grade(height,x,y)-5,2),yaw])
    # Shallow aquatic margin on the same bank as the flowering tree. Keep
    # the central four metres navigable and clear of floating leaves.
    for i,x in enumerate((-1030,-862,-687,381)):
        y = 6670+36*(i%2)
        if grade(height,x,y)<-25 and not paved[504+round(y/100),504+round(x/100)]:
            yield dict(id=f'SouthLily_{i}',family='Aquatic_WaterLily_01',point=[x,y,2.5,i*77])
            woody.add([(x,y)],90)
    # D5 screens belong to a walled court or moon gate, not to a random
    # terrace shoulder. Measure the setback from the actual compound wall.
    gardens = Exclusions()
    for lot in layout['Lots']:
        if lot['typology']=='CourtyardLU' and layout['DistrictById'][lot['id']]==5:
            gardens.add([sj.transform_cm((*p,0),lot['centerCm'],lot['yawDeg']) for p in lot['footprintCm']],580)
    for wall in layout['Connectives']:
        if wall['subfamily']=='CourtyardWall' and layout['DistrictById'][wall['id']]==5:
            gardens.add([wall['centerCm']],1050)
    # Search unpaved banks rather than forcing willows into towpaths.
    ys,xs = np.nonzero(~paved & (shore>0) & (shore<=22))
    banks = [((int(i)-504)*100,(int(j)-504)*100) for i,j in zip(xs,ys)
             if 250<i<738 and 225<j<783]
    require(banks, 'No unpaved banks for willows')
    # Seat the 36 cm rush skirt in real shallows.
    ys,xs = np.nonzero((height > 32768-75) & (height < 32768-10))
    shallows = [((int(i)-504)*100,(int(j)-504)*100) for i,j in zip(xs,ys)
                if 250<i<738 and 225<j<783 and not exclude.occupied((int(i)-504)*100,(int(j)-504)*100,60)]
    # Reserve the scarce shoreline for both willow species before inland
    # trees can claim it. Prefer the larger crown at equal habitat priority.
    for key,(limit,metres,_) in sorted(PLANTS.items(),key=lambda p:('Willow' not in p[0],-p[1][1])):
        rng = random.Random(f'{SEED}/{key}')
        water = key.startswith('Aquatic')
        canopy = key.startswith(('Tree','Bamboo'))
        tall = canopy or key.startswith('Rock')
        reed = key=='Groundcover_Reed_01'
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
            elif 'Willow' in key or reed:
                x,y = rng.choice(banks)
            elif key.startswith(('Tree_Pine','Tree_Deciduous','Rock')):
                y = rng.randint(16100,27500)
            elif 'Bamboo' in key:
                x,y = rng.randint(15100,23400),rng.randint(-26800,14100)
                if not gardens.occupied(x,y,0):
                    continue
            elif key.startswith(('Groundcover','Debris')):
                # The D6 landscape layer is dressed stone. Keep low scatter
                # at the earthen wharf edge, not in gaps between stone slabs.
                x = rng.randint(-18400,-11300)
                y = rng.randint(-27900,14400)
            if not (-25500+radius < x < 23500-radius and abs(y)<28000-radius):
                continue
            # Include half a diagonal for nearest-texel rounding. Tree crown
            # clearance is separate from the root footprint.
            if clearance[504+round(y/100),504+round(x/100)] <= 71+(80 if canopy else radius):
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


def plan_signature(folder, layout, rows, catalog):
    maps = {p:file_hash(TERRAIN/p) for p in [HEIGHT, *(f'T_Shuangjin_Mask_{k}.png'
                                                    for k in (*LAYERS,'PavingExclude','InteriorDry'))]}
    maps.update({k:file_hash(batch.import_source(r['mesh'])) for k,r in catalog.items() if r['category']=='Street'})
    batches = sorted(local_batches(layout,rows,catalog).items())
    print(f'SJ022: {len(batches)} GPU batches, {sum(len(s) for _,s in batches)} sites')
    return dict(schemaVersion=1, revision=sj.REVISION, seed=SEED, inputs=digest([rows,catalog,maps]),
                batches=digest(batches), lights=digest(light_plan(layout,rows,catalog)),
                recipes={k:file_hash(STAGE/f'Scenes/{k}.json') for k in RECIPES},
                layout=sj.INDEX_SHA256,
                height=maps[HEIGHT], sites=file_hash(folder/'Sites.json'),ties=file_hash(folder/'Ties.json'),
                placement=file_hash(folder/'Instances.json'))


def imported_catalog():
    # Preserve authored socket order for the ARCH-009 placement replay.
    _, meshes = batch.manifest()
    return {name:row for name,(_,_,row) in meshes.items()}


def plan_sites(saved):
    layout,catalog = sj.load_layout(),imported_catalog()
    rows = placements(layout,catalog)
    folder = saved/'SJ022'
    folder.mkdir(exist_ok=True, parents=True)
    require(not folder.is_symlink(), 'Linked plan directory')
    marker = folder/'Plan.json'
    marker.unlink(missing_ok=True)
    require((saved/PREVIEWS).resolve()==saved/PREVIEWS, 'Linked preview directory')
    (saved/PREVIEWS/'complete.json').unlink(missing_ok=True)
    height = checked_height(rows,layout)
    ties = list(garland_ties(layout,rows,catalog,height))
    print(f'SJ022: {len(ties)} garland ends, {sum(bool(t["foot"]) for t in ties)} curbside posts')
    sites = list(planting(layout,rows,catalog,height,ties))
    paved = paving_mask()
    for site in sites:
        x,y = site['point'][:2]
        require(not paved[504+round(y/100),504+round(x/100)],site['id']+' over paving')
    print(f'SJ022: {len(sites)} PCG sites, 0 over PavingExclude')
    for name,records in [('Sites',sites),('Ties',ties),('Instances',list(mappings(rows,catalog)))]:
        path = folder/f'{name}.json'
        for old in folder.glob(name+'_[0-9][0-9][0-9].json'):
            old.unlink()
        sj.write_table(path,records)
        require(sj.read_table(path)==sorted(records,key=lambda r:r['id']),name+' readback mismatch')
    require({r['id'] for r in sj.read_table(folder/'Instances.json')}==rows.keys(), 'Incomplete ID map')
    signature = plan_signature(folder,layout,rows,catalog)
    grades = framing.route_grades(layout,lambda x,y: grade(height,x,y))
    handoff = dict(schemaVersion=1,signature=digest(signature),grades=grades)
    (folder/'HandoffGrades.json').write_text(json.dumps(handoff,sort_keys=True),encoding='ascii')
    marker.write_text(json.dumps(signature,sort_keys=True),encoding='utf8')
    print(f'SJ022: {len(rows)} placements, {len(catalog)} designs, {len(sites)} plants/rocks, '
          f'{len(layout["Cover"])} covers, {len(layout["Doors"])} doors, {len(layout["Berths"])} berths')
    print('SJ022 semantic SHA-256:',digest(signature))


def read_plan(saved):
    folder = saved/'SJ022'
    layout,catalog = sj.load_layout(),imported_catalog()
    rows = placements(layout,catalog)
    signature = sj.read_json(folder/'Plan.json')
    require(signature == plan_signature(folder,layout,rows,catalog), 'Stale city plan or terrain; rerun --plan')
    require(sj.read_table(folder/'Instances.json') == sorted(mappings(rows,catalog),key=lambda r:r['id']),
            'Stale instance keys')
    ties = sj.read_table(folder/'Ties.json')
    expected = {row['id']+'_'+side:sj.transform_cm(offset,row['locationCm'],row['yawDeg'])
                for row in rows.values() if catalog[row['variant']]['category']=='LanternGarland'
                for side,offset in catalog[row['variant']]['sockets'].items()}
    require({r['id']:r['end'] for r in ties}==expected,'Incomplete garland sockets')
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


def cpd(component, dry, index, window_mask=0):
    # CPD[1] is an integer bit field, not a normalized luminance or random tint.
    tint,_,wear = variation(index)
    for i, value in enumerate((tint, float(window_mask), wear, float(dry))):
        component.set_default_custom_primitive_data_float(i, value)


def place(mesh, label, pos, yaw=0, folder='Port', *, dry=False, permanent=True, solid=True):
    a = spawn(ue.StaticMeshActor, label, pos, yaw, folder, permanent=permanent)
    comp = a.static_mesh_component
    comp.set_static_mesh(mesh)
    comp.set_collision_profile_name('BlockAll' if solid else 'NoCollision')
    cpd(comp, dry, label)
    return comp


def prepare(saved):
    """Retain the WP package and layer GUIDs. No sibling HLOD redirects, even transiently."""
    require(saved == ROOT/'Saved', 'Prepare only the current worktree')
    signature = read_plan(saved)[-1]
    content = ROOT/'Content'
    archive = saved/'SJ022'/'Previous'
    require(not archive.exists() and not archive.is_symlink(), 'Archive already exists; inspect before rebuilding')
    external = content/'__ExternalActors__/Maps/L_Shuangjin'
    keep = {}
    for path in external.rglob('*.uasset'):
        require(path.resolve()==path, 'Linked actor package')
        data = path.read_bytes()
        for kind in ('WorldDataLayers','WorldPartitionMiniMap'):
            if ('PersistentLevel.'+kind).encode() in data:
                require(kind not in keep, 'Duplicate '+kind)
                keep[kind] = path
    require(len(keep)==2, 'Missing partition metadata')
    for path in (content/'Maps/L_Shuangjin.umap',content/'Maps/L_Shuangjin',
                 content/'__ExternalObjects__/Maps/L_Shuangjin',content/f'Environment/PCG/{PCG}.uasset',external):
        require(path.resolve()==path and path.exists(), 'Missing or linked '+path.name)
        target = archive/path.relative_to(content)
        target.parent.mkdir(parents=True,exist_ok=True)
        if path == external:
            path.rename(target)
        elif path.is_dir():
            shutil.copytree(path,target)
        else:
            shutil.copy2(path,target)
    for path in keep.values():
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(archive/path.relative_to(content),path)
    # The v3 rough opening has changed. Rebuild fitted stops from ARCH-006.
    for variant in sj.load_layout()['DoorsIndex']['variants']:
        (content/f'Maps/L_Shuangjin/Doors/SM_Rebate_{variant}.uasset').unlink(missing_ok=True)
    (archive/'Prepared.txt').write_text(signature,encoding='ascii')
    print('SJ022 archived prior city; preserved partition, HLOD, data layers and minimap')


def open_partition(level, signature):
    marker = ROOT/'Saved/SJ022/Previous/Prepared.txt'
    require(marker.read_text(encoding='ascii') == signature, 'Run --prepare with UE closed')
    require(level.load_level(MAP), 'Cannot reopen partition')
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    require(world.get_name()=='L_Shuangjin' and not any(isinstance(a, (ue.StaticMeshActor,ue.Landscape,
            ue.PCGVolume,ue.MurimDoorActor,ue.PointLight)) for a in actors()), 'Refusing to layer over an existing city')
    for suffix in ('Merged','Instanced'):
        load(MAP+'/HLOD/HLODLayer_'+suffix)
    return world


def actors():
    return ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()


def mesh_library():
    _,specs = batch.manifest()
    materials.bind_meshes(specs)  # read-only mode: imported XYZ, collision, slots, LODs and sockets
    meshes = {key:load(item.ue_package_dir+'/'+key) for key,(item,_,_) in specs.items()}
    inherited = {'SM_'+key for key in PLANTS} | {'SM_YunchuanDeltaHorizon','SM_LanternWard_Skyline'}
    spec = batch.SPEC.read_text(encoding='utf8')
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
        world, str(TERRAIN/HEIGHT), masks, batch.MASTER_ROOT+'M_MurimShuangjinLandscape', 'MurimTerrain')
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
        props(water,reverse_culling=False,cast_shadow=False,component_tags=['StaticMeshComponent'])
        water.get_owner().tags = [key]
    for stem,pos in [('SM_YunchuanDeltaHorizon',(0,0,0)),('SM_LanternWard_Skyline',(-120000,0,0))]:
        comp = place(meshes[stem],stem,pos,solid=False)
        props(comp,reverse_culling=stem=='SM_YunchuanDeltaHorizon',cast_shadow=False)


def batch_component(actor, label):
    subsystem = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    root = subsystem.k2_gather_subobject_data_for_instance(actor)[0]
    handle,reason = subsystem.add_new_subobject(ue.AddNewSubobjectParams(
        parent_handle=root,new_class=ue.HierarchicalInstancedStaticMeshComponent))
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
    template = spawn(ue.Actor,'SJSectorTemplate',(0,0,0),folder='Sectors')
    template.root_component.set_mobility(ue.ComponentMobility.STATIC)
    cells = defaultdict(list)
    for sector,owner,label,_,_ in groups(rows,catalog):
        cells[owner,sector].append(label)
    components = {}
    size = 0
    for (owner,sector),labels in sorted(cells.items(),key=lambda pair:len(pair[1])):
        while size<len(labels):
            batch_component(template,labels[size])
            size += 1
        origin = ue.Vector((SECTOR_CUT[0]+(-25500 if sector[1]=='W' else 23500))/2,
                           (SECTOR_CUT[1]+(-28000 if sector[0]=='N' else 28000))/2,0)
        actor = editor.duplicate_actor(template,world,origin)
        require(actor and not actor.get_editor_property('is_spatially_loaded'),owner+' not resident')
        actor.set_actor_label(owner)
        actor.tags = [owner]
        for comp in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent):
            tag, = comp.get_editor_property('component_tags')
            components[owner,str(tag)] = comp
        require(all((owner,key) in components for key in labels),owner+' missing cell components')
    require(editor.destroy_actor(template),'Unable to remove cell template')
    ue.log(f'[SJ10] {len(cells)} resident sector owners with {len(components)} HISMs')
    return components


def shells(layout,rows,catalog,meshes):
    # Nanite shells retain true per-lot CPD on a single primitive, rather than
    # sharing a random mask with every building in a batch.
    lots = {lot['id']:lot for lot in layout['Lots']}
    for key,row in rows.items():
        if catalog[row['variant']]['artId'] not in SHELLS:
            continue
        mask = lots[row['ownerId']]['windowLitMask']
        require(type(mask) is int and 0 <= mask < 64,key+' invalid window bits')
        comp = place(meshes[row['variant']],key,row['locationCm'],row['yawDeg'],'Buildings')
        comp.get_owner().tags = ['SJShell',key]
        cpd(comp,row['shelteredInterior'],key,mask)


def cull_range(stock):
    # Low target / Epic end (cm); the former also starts the Epic fade band.
    if stock['artId']=='ART-030':
        return 2200,3800
    if stock['artId']=='ART-026' or stock['category'] in ('InteriorLamp','HearthEmbers'):
        return 2800,4800
    if stock['artId']=='ART-033' or stock['category'] in ('Stall','LanternGarland','StreetLantern'):
        return 9500,18000
    if stock['counted'] and stock['category']!='SignalBeacon':
        return 4500,8500
    return 0,0


def dress(rows,catalog,meshes,components):
    for _,owner,label,(name,_,dry,collision),items in groups(rows,catalog):
        comp = components.pop((owner,label))
        comp.set_static_mesh(meshes[name])
        comp.set_collision_profile_name('NoCollision' if collision=='none' else 'BlockAll')
        stock = catalog[name]
        if stock['counted']:
            detail = stock['artId']=='ART-030'
            small = max(stock['spanCm'])<105
            if detail or stock['category'] in ('InteriorLamp','HearthEmbers') or (dry and max(stock['spanCm'])<140):
                comp.set_cast_shadow(False)
            if detail or small:
                # Small wares retain near-field lighting, contact and normal
                # detail, but need no independent distance-field GI primitive.
                props(comp,affect_distance_field_lighting=False,affect_dynamic_indirect_lighting=False)
            if stock['fabric']:
                props(comp,world_position_offset_disable_distance=4500)
        comp.set_cull_distances(*cull_range(stock))
        cpd(comp,dry,owner+label)
        comp.set_num_custom_data_floats(3)
        transforms = [ue.Transform(location=ue.Vector(*r['locationCm']),rotation=ue.Rotator(yaw=r['yawDeg'])) for r in items]
        comp.add_instances(transforms,False,True)
        require(comp.get_instance_count()==len(items), owner+'/'+label)
        for i,r in enumerate(items):
            for slot,value in enumerate(variation(r['id'])):
                require(comp.set_custom_data_value(i,slot,value,i==len(items)-1 and slot==2),r['id'])
    require(not components,'Unused HISM components')


def cover_records(layout):
    for row in sorted(layout['Cover'],key=lambda r:r['id']):
        lo,hi = row['boxCm'][:3],row['boxCm'][3:]
        yield row,ue.Vector(*lo),ue.Vector(*hi)


def shelter(layout):
    # ConvertActors supports the NotPlaceable native fallback.
    editor = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    owner = spawn(ue.Actor,'SJ022_Metadata',(0,0,0))
    editor.convert_actors([owner],ue.MurimCityFallbackDataActor,'')
    actor, = [a for a in actors() if isinstance(a,ue.MurimCityFallbackDataActor)]
    shared._set_always_loaded(actor)
    actor.set_actor_label('SJ022_Fallback')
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


def foliage_points(index, sites):
    points = []
    for j, (x, y, z, yaw) in enumerate(sites):
        loc = ue.Vector(x, y, z)
        pt = shared._pcg_point(loc, ue.Transform(location=loc, rotation=ue.Rotator(yaw=yaw)))
        pt.set_editor_property('seed', SEED + index*10000 + j)
        points.append(pt)
    return points


def foliage(sites):
    graph = shared._new_clean_pcg_graph(PCG)
    builder = shared._PCGBuilder(graph, SEED)
    builder.build_v020_clearing_exclude_node(-1250, -400)
    for i, (key, pts) in enumerate(sorted(sites.items())):
        y = i*350
        source, config = builder.add(ue.PCGCreatePointsSettings, -1000, y)
        props(config, points_to_create=foliage_points(i, pts))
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
    ue.log(f'[SJ10] {len(sites)} live PCG branches')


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


def spread(records, count, *, anchors=()):
    """Fill in the most distant bends after placing any required pools."""
    candidates = list(records)
    chosen = []
    for key in anchors:
        index = next((i for i,r in enumerate(candidates) if r['id']==key),None)
        require(index is not None and len(chosen)<count, f'Invalid site anchor {key}')
        chosen.append(candidates.pop(index))
    while candidates and len(chosen)<count:
        index = max(range(len(candidates)),key=lambda i:min((math.dist(candidates[i]['locationCm'],
                    r['locationCm']) for r in chosen),default=0))
        chosen.append(candidates.pop(index))
    return chosen


def local_batches(layout, rows, catalog):
    from shuangjin_street_levels import PROTECTED_ALL
    protected = PROTECTED_ALL | {
        'BLD_D1_005', 'BLD_D1_027', 'BLD_D1_029', 'CONN_D1_019',
        'BLD_D2_012', 'BLD_D2_065', 'CONN_D2_022', 'LM_CanalWarehouse',
        'LM_CustomsHouse', 'CONN_D3_003', 'CONN_D3_041', 'CONN_D3_057',
        'LM_GrandTeahouse', 'BLD_D4_037', 'BLD_D4_038', 'CONN_D4_048',
        'CONN_D5_011', 'BLD_D5_045', 'LM_HarborShrine', 'CONN_D6_006', 'CONN_D6_044',
    }
    candidates = defaultdict(list)
    first_new = (54,98,37,53,111,20)
    new_fronts = {r['id'] for r in layout['Lots'] if r['kind']=='Modular'
                  and int(r['id'][-3:]) >= first_new[layout['DistrictById'][r['id']]-1]}
    require(len(new_fronts)==66, 'Missing expansion eaves')

    def add(d, kind, owner, pair):
        pos, extent = pair
        sites = candidates[d, kind]
        sites.append(dict(id=len(sites), locationCm=pos, extent=extent, owner=owner))

    def select(sites, limit):
        priority = protected | new_fronts if limit==64 else protected
        anchors = [site['id'] for site in sites if site.get('owner', site['id']) in priority]
        return spread(sites, limit, anchors=anchors)

    fronts,dust = defaultdict(list),defaultdict(dict)
    arcade_covers = {cover['ownerId']: cover['boxCm'] for cover in layout['Cover']
                     if cover['kind'] == 'Arcade'}
    districts = layout['DistrictById'] | {f'D{i}':i for i in range(1,7)}
    for row in rows.values():
        tags = row['motionIds']
        d = districts[row['ownerId']]
        stock = catalog[row['variant']]
        x,y,z = row['locationCm']
        top = z+stock['boundsCm'][5]
        if 'M10' in tags:
            add(d,'Chimney',row['ownerId'],((x,y,top+150),(55,55,175)))
        if 'M11' in tags:
            # ARCH-008's bowl position is already in world cm, not seed space.
            source = row.get('steamSourceCm',(x,y,top))
            add(d,'Cooking',row['ownerId'],(source,(30,30,95)))
        if 'M12' in tags or (d==6 and stock['category']=='Ritual'):
            add(d,'Incense',row['ownerId'],((x,y,top+48),(22,22,70)))
        if 'M14' in tags and row['shelteredInterior']:
            dust[d].setdefault(row['spaceId'],row)
        if stock['category']=='Kit' and 'W01' in tags:
            fronts[d].append(row)
        if row['id'].endswith('_Kettle') and row['shelteredInterior'] and d in (2,4):
            if row['ownerId'] in ('BLD_D2_014','BLD_D2_035','BLD_D2_065') or d==4 and -4400<y<2000:
                add(d,'Cooking',row['ownerId'],((x,y,top+43),(16,16,48)))
        if stock['category']=='MarketArcade':
            if d == 3:
                # Niagara takes world-axis half extents. The receiving arcade's
                # local +Y fascia faces west, the bullion arcade's faces south.
                # Keep the entire source outside the dry paving, not just its centre.
                cover = arcade_covers[row['ownerId']]
                yaw = row['yawDeg']
                require(yaw in (0, 90), row['id'] + ' unexpected arcade orientation')
                for kind, along, across, height, half_z in (
                        ('Drip', 70, 13, 215, 208), ('Splash', 66, 14, 6, 14)):
                    if yaw == 90:
                        pos = (cover[0] - across - 1, y, z + height)
                        extent = (across, along, half_z)
                    else:
                        pos = (x, cover[4] + across + 1, z + height)
                        extent = (along, across, half_z)
                    add(d, kind, row['ownerId'], (pos, extent))
                continue
            # On the canal side the fascia is local +Y. Follow both rake
            # and yaw, falling just outside the timber boards, not through
            # the covered walk. More than one outlet across the 8A canopy.
            offsets = (-306,-153,0,153,306) if row['variant'].endswith('_04') else (0,)
            for u in offsets:
                edge = sj.transform_cm((u,258,0),row['locationCm'],row['yawDeg'])
                add(d,'Drip',row['ownerId'],((edge[0],edge[1],z+215),(70,13,208)))
                add(d,'Splash',row['ownerId'],((edge[0],edge[1],z+6),(66,14,14)))
    for d in range(1,7):
        room_sites = list(dust[d].values())
        priority_rooms = [r for r in room_sites if r['ownerId'] in protected]
        for row in spread(room_sites,6,anchors=[r['id'] for r in spread(priority_rooms,6)]):
            x,y,z = row['locationCm']
            add(d,'Dust',row['ownerId'],((x,y,z+130),(60,60,65)))
        # Include a working threshold and the open tea bay in the same
        # distributed pass. Other sites remain farthest-point selected.
        old = [r for r in fronts[d] if r['id'] not in new_fronts]
        added = [r for r in fronts[d] if r['id'] in new_fronts]
        for i,row in enumerate(select(old,14)+added):
            stock = catalog[row['variant']]
            floor_count = sum(s.startswith('Floor_') for s in stock['sockets'])
            lip = 358 if int(row['variant'][-2:])>=8 else 360*floor_count+28
            front = stock['sockets']['Door_01'][1]-51
            x,y,z = sj.transform_cm((0,front,0),row['locationCm'],row['yawDeg'])
            axis = math.radians(row['yawDeg'])
            # Match transform_cm precision across glibc and the editor's CRT.
            # A one-ulp cosine difference otherwise invalidates the plan hash.
            extent = (round(16+82*abs(math.cos(axis)),6),round(16+82*abs(math.sin(axis)),6),lip/2)
            add(d,'Drip',row['ownerId'],((x,y,z+lip/2),extent))
            add(d,'Splash',row['ownerId'],((x,y,z+12),(66,58,18)))
            if i%2==0:
                corner = sj.transform_cm((stock['boundsCm'][3]-76,front,40),row['locationCm'],row['yawDeg'])
                add(d,'Drain',row['ownerId'],(corner,(38,28,45)))
    for recipe in outdoor_recipes():
        if 'resolvedCanopyBoxCm' in recipe:
            a,b,_,x,y,z = recipe['resolvedCanopyBoxCm']
            # Front drip line follows the actual canopy lip, not the old seed box.
            row = rows[recipe['items'][0]['id']]
            depth = catalog[row['variant']]['spanCm'][1]
            pos = sj.transform_cm((0,-depth/2,-60),((a+x)/2,(b+y)/2,z),recipe['workYawDeg'])
            add(recipe['district'],'Drip',recipe['id'],(pos,(35,35,60)))
    for link in layout['Links']:
        if link['kind']!='canal':
            continue
        d = districts[link['id']]
        for a,b in zip(link['pointsCm'],link['pointsCm'][1:]):
            for fraction in (.25,.75):
                x,y = (u+fraction*(v-u) for u,v in zip(a[:2],b[:2]))
                add(d,'Floaters',link['id'],((x,y,2),(180,150,16)))
    batches = {key: [(site['locationCm'], site['extent']) for site in select(sites,64)]
               for key, sites in candidates.items()}
    counts = Counter()
    for (d,kind),sites in batches.items():
        require(1<=len(sites)<=64,f'D{d} {kind}: GPU containment limit exceeded')
        counts[kind] += len(sites)
    floors = dict(Chimney=6,Cooking=24,Incense=10,Dust=20,Drip=60,Splash=60,Drain=24,Floaters=18)
    require(all(counts[k]>=v for k,v in floors.items()) and len(batches)<=48 and counts.total()>=180,
            f'Incomplete local systems: {counts}')
    for kind,area,minimum in [('Chimney',(4,5),6),('Cooking',(1,2,4),24),('Incense',(6,),10)]:
        require(sum(len(batches.get((d,kind),())) for d in area)>=minimum,kind+' district coverage')
    return dict(batches)


def local_sources(layout, rows, catalog):
    arrays = ue.NiagaraDataInterfaceArrayFunctionLibrary
    batches = local_batches(layout,rows,catalog)
    require({k for _,k in batches}==set(materials.LOCAL),'Missing local source system')
    for (d,kind),sites in sorted(batches.items()):
        name = f'SJ_{kind}_D{d}'
        lo = [min(p[i]-e[i] for p,e in sites)-100 for i in range(3)]
        hi = [max(p[i]+e[i] for p,e in sites)+100 for i in range(3)]
        center = [(a+b)*.5 for a,b in zip(lo,hi)]
        actor = spawn(ue.NiagaraActor,name,center,folder='VFX/Sources',tags=['SJ_'+kind,f'D{d}'])
        comp = actor.niagara_component
        props(comp,auto_activate=False)
        comp.set_asset(load(materials.MOTION+'NS_SJ_'+kind))
        arrays.set_niagara_array_position(comp,'User.SourceLocations',[ue.Vector(*p) for p,_ in sites])
        arrays.set_niagara_array_vector(comp,'User.SourceExtents',[ue.Vector(*v) for _,v in sites])
        comp.set_variable_float('User.SimulationSpeed',1.)
        comp.set_variable_float('User.SpawnRateScale',1.)
        # Cull beyond the furthest source, not at 45 m from the district centre.
        distance = 14000 if kind=='Chimney' else 4500
        comp.set_cull_distance(distance+math.dist(center,hi))
        comp.modify()
    ue.log(f'[SJ10] {len(batches)} GPU batches / {sum(map(len,batches.values()))} local sites')


# Street lanterns / suspended spans / shop bounce pools, per district.
# Additional point sources: 29 named rooms, 5 beacons, 24 Low-only fills.
LIGHT_SCHEDULE = ((7,3,4),(8,5,7),(6,0,2),(9,9,7),(6,0,2),(5,0,2))

# Keep an entrance pool for the worker or vendor as well as the hanging
# lights. The first two of each set cast shadows at Medium and above. The
# shrine brackets share a level pair of unshadowed pools on both tiers.
ENTRY_ANCHORS = {
    1: ('BLD_D1_028_Lantern','BLD_D1_027_Lantern'),
    2: ('BLD_D2_013_Lantern','BLD_D2_065_Lantern','BLD_D2_064_Lantern','QuayTea_East'),
    # Preserve the Customs gate and rim shadow pair. Give the two covered
    # work surfaces and the north return a pool from the existing six.
    3: ('CustomsGate_NorthWest', 'BLD_D3_036_Lantern', 'ReceivingArcade_EastLantern',
        'BullionArcade_NorthLantern', 'BrokerNorth_SideLantern'),
    4: ('BLD_D4_014_Lantern','BLD_D4_013_Lantern','BLD_D4_015_Lantern','LanternFork_West',
        'BLD_D4_001_Lantern'),
    6: ('BLD_D6_013_Lantern','BLD_D6_011_Lantern','TideGate_EntryWest','TideGate_EntryEast'),
}


def light_plan(layout,rows,catalog):
    lots = {r['id']:r for r in layout['Lots']}
    fixtures,shops = defaultdict(list),defaultdict(list)
    pools = {}
    for row in rows.values():
        stock = catalog[row['variant']]
        if stock['artId']!='ART-028':
            continue
        d = layout['DistrictById'][row['ownerId']]
        fixtures[d,stock['category']].append(row)
        if stock['category']=='SignalBeacon':
            tower = row['ownerId']=='LM_HarborShrine'
            x,y,z = row['locationCm']
            # Ignite at the coal bed, below the bronze bail. A particle
            # starts at mid-bowl rather than hovering above the upper rim.
            pos = (x,y,z+stock['spanCm'][2]*.32+16)
            pools['Fire_'+row['id']] = dict(pos=pos,power=3800 if tower else 1650,
                                           radius=950 if tower else 560,shadow=tower)
    for room in layout['Spaces']:
        lot = lots[room['buildingId']]
        d = layout['DistrictById'][lot['id']]
        if room['layout']=='LM_BeaconDeck' or not (room['hasOpenFrontCounter'] or lot['kind']=='Landmark'):
            continue
        a,b,c,x,y,z = room['clearBoxCm']
        center = sj.transform_cm(((a+x)/2,(b+y)/2,(c+z)/2),lot['centerCm'],lot['yawDeg'])
        radius = min(x-a,y-b,z-c)/2-4
        if lot['kind']=='Landmark':
            pools['Room_'+room['id']] = dict(pos=center,power=1380,radius=max(210,radius),room=True)
        else:
            counter = rows[room['id']+'_Counter']['locationCm']
            serving = sj.transform_cm((0,0,202),counter,0)
            # Space the D4 pools by the street entrances so moving a serving
            # table deeper into a bay cannot switch off the west sweet shop.
            # The light itself stays over the counter.
            station = serving
            if d==4:
                sill = catalog[lot['design']]['sockets']['Door_01']
                station = sj.transform_cm(sill,lot['centerCm'],lot['yawDeg'])
            shops[d].append(dict(id=room['id'],locationCm=station,serving=serving,radius=max(292,radius)))
    for d,(lanterns,garlands,rooms) in enumerate(LIGHT_SCHEDULE,1):
        hub = next(r['centerCm'] for r in layout['Links'] if r['kind']=='hub' and r['ownerId']==f'D{d}')
        for family,count in (('StreetLantern',lanterns),('LanternGarland',garlands)):
            candidates = sorted(fixtures[d,family],key=lambda r:math.dist(hub,r['locationCm']))
            require(len(candidates)>=count,f'D{d} missing {family} lights')
            anchors = ENTRY_ANCHORS.get(d,()) if family=='StreetLantern' else ()
            if d==4 and family=='LanternGarland':
                # Keep the shadow pair and both existing pools along
                # the southern approach when moving the cords off roofs.
                anchors = ('LNK_D4_LanternStreetWest_Arc_2_0','LNK_D4_TeahouseRidgeLane_Arc_3_10',
                           'LNK_D4_TeahouseRidgeLane_Arc_1_2','LNK_D4_LanternStreetWest_Arc_0_4')
            for i,row in enumerate(spread(candidates,count,anchors=anchors)):
                x,y,z = row['locationCm']
                garland = family=='LanternGarland'
                height = catalog[row['variant']]['spanCm'][2]
                # Keep the rest bench in the west arcade out of direct glare.
                # The two opposite service counters need the wider pool.
                radius = 695 if garland else 510
                if row['id']=='BLD_D4_013_Lantern':
                    radius = 235
                power = (1100 if garland else 880)*(1.35 if d==4 else 1.)
                pools['Entry_'+row['id']] = dict(pos=(x,y,z-height*(.84 if garland else .62)),
                                                power=power,radius=radius,shadow=i<2)
        candidates = sorted(shops[d],key=lambda r:(not r['id'].startswith(('BLD_D2_035_', 'BLD_D4_014_')),
                                                   math.dist(hub,r['locationCm'])))
        # Keep the shelf lamp's fill on the silk counter opposite the
        # sheltered quay. Retain the two hub counters selected above.
        fixed = ('BLD_D2_035_Sp_01','BLD_D2_065_Sp_01') if d==2 else ()
        selected = spread(candidates,max(rooms,4),anchors=fixed)
        for i,shop in enumerate(selected):
            params = dict(pos=shop['serving'],radius=shop['radius'],room=True)
            if i<rooms:
                pools['Shop_'+shop['id']] = dict(**params,power=1350 if d==4 else 1000)
            if i<4:
                pools['Bounce_'+shop['id']] = dict(**params,power=510,low=True)
    require(len(pools)==140 and sum(p.get('shadow',False) for p in pools.values())<=32,
            'Incomplete or excessive light schedule')
    # Conservative all-direction upper bound: each 4 m square touched by the
    # draw sphere is counted even if the source is behind a wall or camera.
    occupancy = Counter()
    for pool in pools.values():
        x,y,_ = pool['pos']
        r = 1800 if pool.get('room') else 3200
        for u in range(math.floor((x-r)/400),math.floor((x+r)/400)+1):
            for v in range(math.floor((y-r)/400),math.floor((y+r)/400)+1):
                if math.hypot(x-400*u-200,y-400*v-200)<=r+math.sqrt(2)*200:
                    occupancy[u,v] += 1
    require(max(occupancy.values())<=28,'Excessive local light overlap')
    print(f'SJ022: {len(pools)} point lights; conservative peak {max(occupancy.values())}/28')
    return pools


def light(key,pos,power,radius,*,shadow=False,low=False,room=False):
    tag = 'MurimLowTierInteriorFill' if low else 'MurimUrbanLight'
    actor = spawn(ue.PointLight,key,pos,folder='Lighting',tags=[tag,key])
    comp = actor.light_component
    comp.set_mobility(ue.ComponentMobility.MOVABLE)
    comp.set_cast_shadows(shadow)
    # Hero shadow pools render at Medium+ only. Unshadowed fixtures, Lumen
    # emissives and the separate Low bounce set retain the street hierarchy.
    if shadow:
        props(comp,detail_mode=ue.DetailMode.DM_MEDIUM)
    props(comp,intensity_units=ue.LightUnits.LUMENS,use_temperature=True,temperature=2650.,
          attenuation_radius=radius,source_radius=12.,max_draw_distance=1800. if room else 3200.,
          indirect_lighting_intensity=1.45,max_distance_fade_range=600.,volumetric_scattering_intensity=.16)
    comp.set_light_color(ue.LinearColor(1.,1.,1.,1.))
    comp.set_intensity(power)
    comp.set_visibility(False)


def lighting(layout,rows,catalog):
    for key,params in light_plan(layout,rows,catalog).items():
        light(key,**params)
        if key.startswith('Fire_'):
            effect('BeaconFlame','MurimBeaconFlameVfx',params['pos'],key)
    for d in range(1,7):
        hearths = [r for r in rows.values() if catalog[r['variant']]['category']=='HearthEmbers'
                   and layout['DistrictById'][r['ownerId']]==d]
        for row in spread(hearths,2):
            x,y,z = row['locationCm']
            pos = (x,y,z+catalog[row['variant']]['spanCm'][2]*.9)
            effect('HearthFlame','MurimHearthFlameVfx',pos,row['id'])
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
    audit_dirty()
    load('/Game/Core/MPC_SJMotion')
    batch.make_grid()  # Reject >32 candidates/cell before touching the map.
    level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    meshes = mesh_library()
    world = open_partition(level,signature)
    # The foliage defaults require 6 * 256 instances before UE builds an
    # occlusion layer. City mesh pools are much smaller and span whole blocks.
    # Set editor-only tree construction inputs before adding any instances;
    # the cluster tree and occlusion layer are serialized with each HISM.
    # A leaf containing cups from opposite ends of a district survives the
    # 38 m distance test almost everywhere. Split down to individual stock
    # while retaining one draw pool per mesh/sector. This is an editor-only
    # cluster build input, not a global reduction of runtime view distance.
    for command in ('foliage.MinInstancesPerOcclusionQuery 2','foliage.MinOcclusionQueriesPerComponent 2',
                    'foliage.MinVertsToSplitNode 1'):
        ue.SystemLibrary.execute_console_command(world,command)
    components = cell_components(world,rows,catalog)
    landscape(world,meshes,rows)
    shelter(layout)
    shells(layout,rows,catalog,meshes)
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
    ue.log(f'[SJ10] Saved {len(actors())} actors, semantic SHA-256: {signature}')


def check_transform(xf,row):
    delta = (xf.rotation.rotator().yaw-row['yawDeg']+180)%360-180
    require(math.dist(xf.translation.to_tuple(),row['locationCm'])<=.1 and abs(delta)<.01
            and math.dist(xf.scale3d.to_tuple(),(1,1,1))<.0001,row['id']+' transform mismatch')


def verify_cells(snapshot,rows,catalog):
    actual = {}
    for actor in snapshot:
        for tag in actor.tags:
            if not str(tag).startswith('SJSector_'):
                continue
            for comp in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent):
                label, = comp.get_editor_property('component_tags')
                key = str(tag),str(label)
                require(key not in actual,'Duplicate '+str(key))
                actual[key] = comp
    total = 0
    sectors = Counter()
    for sector,owner,label,(name,_,dry,collision),items in groups(rows,catalog):
        sectors[sector] += 1
        comp = actual.pop((owner,label))
        data = comp.get_editor_property('custom_primitive_data').get_editor_property('data')
        custom = comp.get_editor_property('per_instance_sm_custom_data')
        profile = 'NoCollision' if collision=='none' else 'BlockAll'
        require(tuple(comp.get_cull_distances())==cull_range(catalog[name]),owner+'/'+label+' cull mismatch')
        require(comp.get_editor_property('static_mesh').get_name()==name and len(data)>=4 and data[3]==float(dry)
                and comp.get_instance_count()==len(items) and len(custom)==3*len(items)
                and str(comp.get_collision_profile_name())==profile,owner+'/'+label+' binding mismatch')
        for i,item in enumerate(items):
            check_transform(comp.get_instance_transform(i,world_space=True),item)
            require(math.dist(tuple(custom[3*i+j] for j in range(3)),variation(item['id']))<.00001,item['id'])
        total += len(items)
    require(not actual and set(sectors)==set(SECTORS),'Stale instance groups or missing sector')
    ue.log(f'[SJ10] {total} saved HISM instances verified: {dict(sectors)}')


def verify_shells(snapshot,layout,rows,catalog):
    lots = {lot['id']:lot for lot in layout['Lots']}
    expected = {k:r for k,r in rows.items() if catalog[r['variant']]['artId'] in SHELLS}
    for actor in snapshot:
        if 'SJShell' not in actor.tags:
            continue
        key = str(actor.tags[1])
        row = expected.pop(key)
        comp = actor.static_mesh_component
        check_transform(actor.get_actor_transform(),row)
        data = comp.get_editor_property('custom_primitive_data').get_editor_property('data')
        require(comp.get_editor_property('static_mesh').get_name()==row['variant'] and len(data)>=4
                and data[1]==lots[row['ownerId']]['windowLitMask'] and data[3]==float(row['shelteredInterior']),
                key+' invalid window bits or shelter flag')
    require(not expected,'Missing architectural shells')
    kit_count = sum(1 for r in rows.values() if catalog[r['variant']]['category'] == 'Kit')
    lm_count = sum(1 for r in rows.values() if catalog[r['variant']]['artId'] == 'ART-025')
    ue.log(f'[SJ10] {kit_count} kits + {lm_count} landmark shells: window CPD[1] and dry CPD[3] verified')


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
    sources = local_batches(layout,rows,catalog)
    batch_count,site_count = len(sources),sum(map(len,sources.values()))
    arrays = ue.NiagaraDataInterfaceArrayFunctionLibrary
    for actor in snapshot:
        if isinstance(actor,ue.NiagaraActor):
            asset = actor.niagara_component.get_asset()
            require(asset, 'Empty Niagara actor')
            if asset.get_path_name().startswith(materials.MOTION):
                comp = actor.niagara_component
                name = asset.get_name()
                require(name[3:] in actor.tags and not comp.get_editor_property('auto_activate'),
                        name+' invalid source binding')
                expected = sources.pop((int(str(actor.tags[1])[1:]),name.removeprefix('NS_SJ_')))
                points = arrays.get_niagara_array_position(comp,'User.SourceLocations')
                widths = arrays.get_niagara_array_vector(comp,'User.SourceExtents')
                require(len(points)==len(widths)==len(expected),name+' missing saved arrays')
                for (p,w),point,width in zip(expected,points,widths,strict=True):
                    require(math.dist(point.to_tuple(),p)<.01 and math.dist(width.to_tuple(),w)<.01,
                            name+' changed source position or extent')
    require(not sources,'Incomplete local emitter bindings')
    ue.log(f'[SJ10] {len(layout["Doors"])} doors, {len(layout["Berths"])} hulls with paired lines and collars, '
           f'{batch_count} local Niagara batches / {site_count} saved source pairs')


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
    obsolete = packages('v0.2.1') - packages('v0.2.2')
    require(not any(p in name for name in obsolete for p in batch.PROTECTED),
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
    ue.log(f'[SJ10] Retired {len(pending)} unreferenced meshes; 0 city redirects')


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
        if d['buildingId'] not in lots or not d['from'].startswith('PUB_'):
            continue
        name = 'SM_Rebate_'+d['variant']
        dry = d['hingeSign']<0 or d['variant']=='SlidingLattice'
        catalog[name] = dict(artId='ART-024',category='Rebate',collision='UBX',counted=False)
        key = d['doorId']+'_Fit'
        trim[key] = dict(id=key,layer='Rebate',materialClass='Timber',variant=name,shelteredInterior=dry,
                         locationCm=d['locationCm'],yawDeg=d['yawDeg']+(0 if dry else 180))
    if lock and not any(str(t).endswith('_Fit') for a in snapshot for t in a.tags):
        meshes = {'SM_Rebate_'+k:lining('SM_Rebate_'+k,v) for k,v in layout['DoorsIndex']['variants'].items()}
        dress(trim,catalog,meshes,cell_components(world,trim,catalog))
    return trim


def rig_members(ties):
    """World-space fittings, not additional inventory or gameplay fixtures."""
    for tie in ties:
        x,y,z = tie['anchor']
        end = tie['end']
        sector = ('N' if end[1]<0 else 'S') + ('W' if end[0]<0 else 'E')
        yield sector,'Cord',end,(x,y,z),1.38
        if tie['foot']:
            base = tie['foot'][2]
            yield sector,'Stone',(x,y,base),(x,y,base+53),17
            yield sector,'Stone',(x,y,base+47),(x,y,base+58),19
            yield sector,'Timber',(x,y,base+56),(x,y,z+17),9
            for collar in (base+60,z-8,z+6):
                yield sector,'Band',(x,y,collar),(x,y,collar+5),11
            yield sector,'Timber',(x,y,z+14),(x,y,z+21),13


def fit_garlands(snapshot,lock):
    # Use the same engine unit section as AMurimBerthActor's fitted moorings.
    # Its endpoints are -50/+50 on Z. Imported city mesh scales remain 1:1.
    cylinder = load('/Engine/BasicShapes/Cylinder')
    finishes = {'Cord':'Waterfront/MI_SJ_CoastalBank_WharfTimberWrap_Exposed',
                'Timber':'Architecture/MI_SJ_Architecture_TimberWrap',
                'Band':'Waterfront/MI_SJ_CoastalBank_WharfTimberWrap_Exposed',
                'Stone':'Architecture/MI_SJ_Architecture_StoneWrap'}
    grouped = defaultdict(list)
    ties = sj.read_table(ROOT/'Saved/SJ022/Ties.json')
    for sector,kind,a,b,radius in rig_members(ties):
        grouped[sector,kind].append((ue.Vector(*a),ue.Vector(*b),radius))
    existing = {str(a.tags[1]):a for a in snapshot if 'SJStays' in a.tags}
    build = lock and not existing
    for sector in SECTORS:
        if build:
            actor = spawn(ue.Actor,'SJStays_'+sector,(0,0,0),folder='Sectors',tags=['SJStays',sector])
            actor.root_component.set_mobility(ue.ComponentMobility.STATIC)
            for kind in finishes:
                batch_component(actor,kind)
        else:
            actor = existing.pop(sector)
        for comp in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent):
            kind = str(comp.get_editor_property('component_tags')[0])
            members = grouped.pop((sector,kind))
            material = load(CITY+finishes[kind])
            profile = 'NoCollision' if kind in ('Cord','Band') else 'BlockAll'
            if build:
                comp.set_static_mesh(cylinder)
                comp.set_material(0,material)
                comp.set_collision_profile_name(profile)
                comp.set_cull_distances(9500,18000)
                comp.set_cast_shadow(kind!='Cord')
                transforms = [ue.Transform(location=(a+b)*.5,rotation=ue.MathLibrary.make_rot_from_z(b-a),
                              scale=ue.Vector(r/50,r/50,(b-a).length()/100)) for a,b,r in members]
                comp.add_instances(transforms,False,True)
            require(comp.get_instance_count()==len(members) and comp.get_material(0)==material
                    and str(comp.get_collision_profile_name())==profile,sector+' invalid '+kind)
            for i,(a,b,_) in enumerate(members):
                xf = comp.get_instance_transform(i,world_space=True)
                for z,point in ((-50,a),(50,b)):
                    require((xf.transform_location(ue.Vector(0,0,z))-point).length()<.1,'Detached garland stay')
    require(not existing and not grouped,'Stale or missing garland fittings')
    ue.log(f'[SJ10] Both ends of {len(ties)//2} garlands fitted; curb posts clear of stall lanes')


def fitted_returns(snapshot,catalog,lock):
    # The Nanite path ignores the component reverse-cull flag on these lofts.
    # Only the cut reveals and ashlar returns need back-face shading. Inherit
    # textures, weather and tint from the existing MIs; never mutate imports.
    returns = {'ConnectiveStoneClamp','WeatheredPlasterClamp','CurvedFlagstoneClamp'}
    overrides = {}
    for actor in snapshot:
        if not any(str(tag).startswith('SJSector_') for tag in actor.tags):
            continue
        for comp in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent):
            mesh = comp.get_editor_property('static_mesh')
            row = catalog[mesh.get_name()]
            if row['category'] not in ('MasonryRetain','CourtyardWall'):
                continue
            for i in range(comp.get_num_materials()):
                parent = mesh.get_material(i)
                key = parent.get_name().removeprefix('MI_SJ_Architecture_')
                if key not in returns:
                    continue
                if key not in overrides:
                    name = 'MI_SJ_Return_'+key
                    path = MAP+'/Returns/'+name
                    if lock and not ue.EditorAssetLibrary.does_asset_exist(path):
                        inst = load_or_create_asset(MAP+'/Returns',name,ue.MaterialInstanceConstant,
                                                    ue.MaterialInstanceConstantFactoryNew())
                        ue.MaterialEditingLibrary.set_material_instance_parent(inst,parent)
                        options = inst.get_editor_property('base_property_overrides')
                        props(options,override_two_sided=True,two_sided=True)
                        props(inst,base_property_overrides=options)
                        ue.MaterialEditingLibrary.update_material_instance(inst)
                        materials.stats(inst)
                        save_asset(inst,name)
                    overrides[key] = load(path)
                inst = overrides[key]
                if lock and comp.get_material(i)!=inst:
                    actor.modify()
                    comp.modify()
                    comp.set_material(i,inst)
                options = inst.get_editor_property('base_property_overrides')
                require(comp.get_material(i)==inst and inst.get_editor_property('parent')==parent
                        and options.get_editor_property('override_two_sided') and options.get_editor_property('two_sided'),
                        mesh.get_name()+' missing return faces')
    require(overrides.keys()==returns,'Missing masonry surface family')


def verify_lighting(snapshot,layout,rows,catalog):
    expected = light_plan(layout,rows,catalog)
    pools = Counter()
    shadows = 0
    for actor in snapshot:
        if not isinstance(actor,ue.PointLight):
            continue
        key = str(actor.tags[1])
        record = expected.pop(key)
        comp = actor.light_component
        is_low = record.get('low',False)
        casts = record.get('shadow',False)
        require(('MurimLowTierInteriorFill' if is_low else 'MurimUrbanLight') in actor.tags
                and math.dist(actor.get_actor_location().to_tuple(),record['pos'])<.01
                and comp.get_editor_property('intensity_units')==ue.LightUnits.LUMENS
                and abs(comp.get_editor_property('intensity')-record['power'])<.01
                and abs(comp.get_editor_property('attenuation_radius')-record['radius'])<.01
                and comp.get_editor_property('use_temperature') and comp.get_editor_property('temperature')==2650
                and comp.get_editor_property('max_draw_distance')==(1800 if record.get('room') else 3200)
                and comp.get_editor_property('max_distance_fade_range')==600
                and comp.get_editor_property('cast_shadows')==casts
                and (not casts or comp.get_editor_property('detail_mode')==ue.DetailMode.DM_MEDIUM),
                key+' invalid light pool')
        pools[key.split('_')[0]] += 1
        shadows += int(casts)
    flames = Counter(a.niagara_component.get_asset().get_name() for a in snapshot if isinstance(a,ue.NiagaraActor))
    require(not expected and 0<shadows<=32 and pools['Bounce']<=24 and pools['Fire']==flames['NS_BeaconFlame']==5
            and flames['NS_HearthFlame']==12, 'Incomplete lighting schedule')
    ue.log(f'[SJ10] Verified {dict(pools)}; {shadows} Medium+ shadow pools')


def verify_saved(lock=False):
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    require(world.get_path_name().split('.')[0]==MAP, 'Reopen the city partition first')
    layout,catalog,rows,sites,signature = read_plan(ROOT/'Saved')
    trim = fit_stops(world,layout,catalog,actors(),lock)
    fit_garlands(actors(),lock)
    snapshot = list(actors())
    fitted_returns(snapshot,catalog,lock)
    for actor in snapshot:
        if isinstance(actor,(ue.MurimDoorActor,ue.MurimBerthActor,ue.MurimCityFallbackDataActor,
                             ue.MurimInteriorShelterVolume,ue.PCGVolume)) or any(
                str(t).startswith(('SJSector_','SJShell')) for t in actor.tags):
            require(not actor.get_editor_property('is_spatially_loaded'),actor.get_name()+' not resident')
    check_landscape(snapshot)
    ue.log('[SJ10] ALandscape: 4 proxies, 64 components')
    verify_cells(snapshot,rows|trim,catalog)
    verify_shells(snapshot,layout,rows,catalog)
    verify_dynamic(snapshot,layout,rows,catalog)
    verify_cover(snapshot,layout)
    # Check the two water sheets independently of the district floater batches.
    water = [a for a in snapshot if isinstance(a,ue.StaticMeshActor)
             and any(str(t) in ('EstuaryWater','CanalNetwork') for t in a.tags)]
    require(len(water)==2 and {str(a.tags[0]) for a in water}=={'EstuaryWater','CanalNetwork'},'Missing water sheets')
    for actor in water:
        key = str(actor.tags[0])
        check_transform(actor.get_actor_transform(),rows[key])
        comp = actor.static_mesh_component
        require(comp.get_editor_property('static_mesh').get_name()==rows[key]['variant']
                and not comp.get_editor_property('reverse_culling') and not comp.get_editor_property('cast_shadow'),key)
    verify_lighting(snapshot,layout,rows,catalog)
    volume, = [a for a in snapshot if isinstance(a,ue.PCGVolume)]
    # Compare directly, not via unstable .05 rounding ties.
    expected = sorted(('SM_'+key,x,y,z) for key,points in sites.items() for x,y,z,_ in points)
    actual = sorted((mesh.get_name(),*xf.translation.to_tuple()) for mesh,xf in shared._instances(volume))
    worst = 0.
    for planned,placed in zip(expected,actual,strict=True):
        error = math.dist(planned[1:],placed[1:])
        require(planned[0]==placed[0] and error<=.01,f'PCG mismatch: {planned} vs {placed}')
        worst = max(worst,error)
    ue.log(f'[SJ10] Max PCG displacement {worst:.6f} cm')
    pcg = volume.get_editor_property('pcg_component')
    if lock:
        # Niagara can mark systems dirty on PostLoad. Never save them: lock only
        # the current level/OFPA, rejecting any new foreign write from this step.
        on_load = foreign_dirty()
        ue.log('[SJ10] Excluded PostLoad packages: '+str(sorted(on_load)))
        calibrate(snapshot)
        if pcg.get_editor_property('activated'):
            volume.modify()
            props(pcg,activated=False)
        audit_dirty(on_load)
        require(ue.get_editor_subsystem(ue.LevelEditorSubsystem).save_current_level(),'Cannot lock generated foliage')
    else:
        require(not pcg.get_editor_property('activated'),'Run -SJLock before preview')
    migrate_packages(lock)
    ue.log(f'[SJ10] Reopened {len(rows)} placements; {len(actual)} PCG points; semantic SHA-256: {signature}')
    return signature


# Eye and aim in world cm. These are editor inspection lenses, not PT camera
# overrides. ARCH-011 calibrates the packaged cameras against the locked map.
BOARDS = framing.BOARDS


def views(phase):
    recipes = {r['id']:r for r in outdoor_recipes()}
    # Use clear approaches instead of turning a lens directly into the next
    # pitch. Keep the unmodified publication eye for deep courtyard stalls.
    for d,(scene,stall) in enumerate(((17,1),(22,1),(5,11),(9,29),(9,1),(1,9)),1):
        for prefix,key in [('District',f'SCN_D{d}_{scene:02}'),('Market',f'STL_D{d}_{stall:03}')]:
            sample = recipes[key]
            x,y,z = sample['approachCm']
            u,v,w = sample['targetCm']
            eye = sample['viewCm'] if math.hypot(x-u,y-v)>750 else (x,y,z+172)
            yield f'{prefix}_D{d}',eye,(u,v,w+48)
    for key,(_,state,origin,target) in BOARDS.items():
        if state==phase:
            yield key,origin,target


def preview_sources(components,night,rain,snow,season):
    rates = dict(Chimney=.45+.55*max(night,.85*snow),Cooking=1.-.325*night,
                 Incense=.65+.35*night,Dust=.15 if rain else .35 if night else 1.,
                 Drip=rain,Drain=rain,Splash=rain,Floaters=(0.,.65,.95,0.)[season])
    for comp in components:
        kind = comp.get_asset().get_name().removeprefix('NS_SJ_')
        comp.set_force_solo(True)
        comp.set_variable_float('User.SimulationSpeed',1.)
        comp.set_variable_float('User.SpawnRateScale',rates[kind])
        comp.set_variable_vec3('User.WindVector',ue.Vector(.78,.18,0.))
        comp.set_visibility(bool(rates[kind]))
        if rates[kind]:
            comp.activate(True)
        else:
            comp.deactivate()


def preview_frames(out, survey=None):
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
    local = [a.niagara_component for a in actors() if isinstance(a,ue.NiagaraActor)
             and a.niagara_component.get_asset().get_name().startswith('NS_SJ_')]
    gbuffer = {} if survey else graph._build_gbuffer_pp_materials()
    grid = batch.make_grid()
    subsystem = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    ue.SystemLibrary.execute_console_command(world,'Editor.AsyncAssetCompilationFinishAll')
    camera = spawn(ue.SceneCapture2D,'Inspect',(0,0,0),permanent=False)
    cap = camera.capture_component2d
    rt = ue.RenderingLibrary.create_render_target2d(world,1280,720,ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    epic = ue.RenderingLibrary.create_render_target2d(world,2560,1440,ue.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    graph._configure_preview_capture(cap,rt,75.)
    mpc = load(graph.MPC_PATH)
    motion = load('/Game/Core/MPC_SJMotion')
    settings = cap.get_editor_property('post_process_settings')
    props(settings,override_dynamic_global_illumination_method=True,
          dynamic_global_illumination_method=ue.DynamicGlobalIlluminationMethod.LUMEN,
          override_reflection_method=True,reflection_method=ue.ReflectionMethod.LUMEN)
    props(cap,post_process_settings=settings)
    hashes,poses = {},{}
    for phase in PHASES:
        lenses = ([(f'Probe_{i:03}',eye,aim) for i,(state,eye,aim) in enumerate(survey) if state==phase]
                  if survey else list(views(phase)))
        if not lenses:
            continue
        night,rain,snow = (float(phase==p) for p in ('Night','Rain','Snow'))
        # Drive both the sky dome MPC and the emitters: leaving the sun above
        # the horizon feeds a daytime capture back into the night skylight.
        sun.set_actor_rotation(ue.Rotator(pitch=30. if night else -37.,yaw=-29.),False)
        moon.set_actor_rotation(ue.Rotator(pitch=-30. if night else 37.,yaw=151.),False)
        sun.light_component.set_intensity(0. if night else 2.9 if rain else 4.2 if snow else 9.4)
        sun.light_component.set_light_color(ue.LinearColor(*((.84,.89,.96,1.) if rain or snow else (1.,.935,.84,1.))))
        moon.light_component.set_intensity(.28*night)
        moon.light_component.set_light_color(ue.LinearColor(.48,.62,.92,1.))
        sky.set_intensity(.045 if night else 2.75 if rain else 1.50 if snow else .92)
        sky_color = {'Day':(.72,.82,.96),'Night':(.34,.44,.66),'Rain':(.74,.82,.91),'Snow':(.86,.91,.98)}
        sky.set_light_color(ue.LinearColor(*sky_color[phase],1.))
        props(sky,lower_hemisphere_is_black=True,indirect_lighting_intensity=.32 if night else 1.75 if rain or snow else 2.2)
        if night or rain or snow:
            props(fog,fog_density=.0028 if night else .017 if rain else .015,start_distance=18000.,
                  fog_max_opacity=.36 if night else .52 if rain else .54,
                  fog_inscattering_luminance=ue.LinearColor(*((.035,.048,.075) if night else (.62,.70,.80)),1.))
        props(settings,override_auto_exposure_min_brightness=True,auto_exposure_min_brightness=.35 if night else -.65,
              override_auto_exposure_max_brightness=True,auto_exposure_max_brightness=3.1 if night else 2.15,
              override_auto_exposure_bias=True,auto_exposure_bias=-.35*night,
              override_lumen_skylight_leaking=True,lumen_skylight_leaking=0. if night else .03 if rain or snow else .08,
              override_film_toe=True,film_toe=.39 if night else .24)
        props(cap,post_process_settings=settings)
        for light_component in lights:
            light_component.set_visibility(bool(night))
        season = int(rain+2*night+3*snow)
        tint = ((1.12,1.18,.68,1.),(.84,1.02,.72,1.),(1.3,.64,.24,1.),(.78,.76,.66,1.))[season]
        wet = rain  # 7A is a clear night; only the pavement finish supplies dew.
        hour = 23 if night else 12 if rain else 11
        graph._set_mpc_state(world,mpc,dict(TimeOfDay01=hour/24,WindTime=2.,WindStrength=.85,
                             SeasonIndex=season,DeciduousBareness=snow,WarmFloraActivity=1.-snow,
                             RainIntensity=rain,Wetness=wet,PuddleFill=wet,SnowIntensity=snow,
                             SnowCover=snow,FrostLevel=snow,SpringBlossomWeight=float(season==0)),
                             {'SunDirection':(*(-sun.get_actor_forward_vector()).to_tuple(),0.),
                              'MoonDirection':(*(-moon.get_actor_forward_vector()).to_tuple(),0.),
                              'SeasonalFoliageTint':tint})
        # Not part of the legacy valley helper's scalar list.
        library = getattr(ue,'MaterialLibrary',getattr(ue,'KismetMaterialLibrary',None))
        library.set_scalar_parameter_value(world,mpc,'UrbanLightWeight',night)
        library.set_scalar_parameter_value(world,motion,'Runoff01',rain)
        library.set_scalar_parameter_value(world,motion,'PhaseSec',2.)
        library.set_vector_parameter_value(world,motion,'Gust012',ue.LinearColor(.8,.6,.4,0.))
        preview_sources(local,night,rain,snow,season)
        # Editor worlds have no gameplay subsystem to activate the placed fires.
        if night:
            for comp in flames:
                comp.set_force_solo(True)
                comp.set_variable_float('User.UrbanLightWeight',night)
                comp.set_variable_float('User.SpawnRateScale',1.)
                comp.set_variable_float('User.SimulationSpeed',1.)
                comp.set_variable_vec3('User.WindVector',ue.Vector(.78,.18,0.))
        sky.recapture_sky()
        for _ in range(45):
            yield
        # GPU fire needs the same warm-up as the local weather emitters in
        # a non-ticking editor world. Never persist preview simulation state.
        for comp in local + (flames if night else []):
            if comp.is_visible():
                comp.activate(True)
                comp.advance_simulation(90,1./30.)
        for key,origin,target in lenses:
            ue.log(f'[SJ10] Preview {phase}/{key}')
            output = epic if key in BOARDS else rt
            cap.texture_target = output
            poses[key+'_'+phase] = [origin,target]
            loc = ue.Vector(*origin)
            rotation = ue.MathLibrary.find_look_at_rotation(loc,ue.Vector(*target))
            camera.set_actor_location_and_rotation(loc,rotation,False,True)
            editor.set_level_viewport_camera_info(loc,rotation)
            particles = None
            if rain or snow:
                pos = (origin[0],origin[1],origin[2]+(2000 if rain else 1500))
                particles = materials.preview_particles(world,subsystem,phase+'Precipitation',pos,grid)
            for _ in range(24 if survey else 120):
                yield
            if particles:
                particles.niagara_component.activate(True)
                particles.niagara_component.advance_simulation(90,1./30.)
            for channel in (('lit',) if survey else CHANNELS):
                post = None if channel=='lit' else gbuffer[channel]
                graph._apply_pp_blendable(cap,post)
                for _ in range(16 if survey else 48 if post is None else 6):
                    cap.capture_scene()
                    yield
                name = f'{key}_{phase}_{channel}.png'
                ue.RenderingLibrary.export_render_target(world,output,str(out),name)
                hashes[name] = file_hash(out/name)
                graph._apply_pp_blendable(cap,None,post)
            if particles:
                subsystem.destroy_actor(particles)
    subsystem.destroy_actor(camera)
    marker = dict(schemaVersion=1,signature=signature,poses=poses,tiles=hashes)
    (out/'complete.json').write_text(json.dumps(marker,sort_keys=True),encoding='ascii')


def stitch(saved):
    from PIL import Image
    folder = saved/PREVIEWS
    marker = sj.read_json(folder/'complete.json')
    require(marker['schemaVersion']==1 and marker['signature']==read_plan(saved)[-1],'Stale preview')
    out = ROOT/'Saved'/PREVIEWS
    out.mkdir(exist_ok=True,parents=True)
    from PIL import ImageDraw, ImageOps
    parity = Image.new('RGB',(1920,8*564),(22,35,39))
    draw = ImageDraw.Draw(parity)
    for phase in PHASES:
        lenses = list(views(phase))
        for key,eye,aim in lenses:
            require(marker['poses'].pop(key+'_'+phase)==[list(eye),list(aim)],key+' stale camera')
        for channel in CHANNELS:
            sheet = Image.new('RGB',(2560,4320))
            for i,(key,_,_) in enumerate(lenses):
                name = f'{key}_{phase}_{channel}.png'
                require(file_hash(folder/name)==marker['tiles'].pop(name), name+' modified')
                with Image.open(folder/name) as tile:
                    expected = (2560,1440) if key in BOARDS else (1280,720)
                    require(tile.size==expected,name+' invalid dimensions')
                    if channel=='lit':
                        lo,hi = tile.convert('L').getextrema()
                        require(hi>lo,name+' blank frame')
                    if key not in BOARDS:
                        sheet.paste(tile.convert('RGB'),(1280*(i%2),720*(i//2)))
                    elif channel=='lit':
                        # Board pixels are only used in this non-shipping inspection sheet.
                        art = 'ART-'+BOARDS[key][0]+'.png'
                        top = list(BOARDS).index(key)*564
                        with Image.open(ROOT/'docs/references/v0.2.2'/art) as ref:
                            paired = ImageOps.contain(ref.convert('RGB'),(960,540))
                            parity.paste(paired,((960-paired.width)//2,top))
                        parity.paste(tile.convert('RGB').resize((960,540),Image.Resampling.LANCZOS),(960,top))
                        draw.text((6,top+544),f'{key}  {art}   |   SJ022 editor preview: {phase}',fill='white')
            sheet.save(out/f'SJ022_{phase}_{channel}.png')
            if channel=='lit':
                sheet.resize((1280,2160),Image.Resampling.LANCZOS).save(out/f'Districts_{phase}.jpg',quality=92)
    require(not marker['tiles'] and not marker['poses'],'Unexpected preview outputs')
    parity.save(out/'LookLock.jpg',quality=95)
    for i in range(0,8,2):
        parity.crop((0,i*564,1920,(i+2)*564)).save(out/f'LookLock_{i+1}-{i+2}.jpg',quality=94)
    print('SJ022: 6 districts × scene + stall × 4 states, 8 Look-Lock pairs, 280 verified tiles')


if __name__=='__main__':
    if not batch.ue:
        commands = {'--compile':compile_city, '--plan':plan_sites, '--prepare':prepare, '--stitch':stitch}
        if len(sys.argv)!=3 or sys.argv[1] not in commands:
            raise SystemExit('Use --compile, --plan, --prepare or --stitch with PROJECT/Saved')
        saved = Path(sys.argv[2]).absolute()
        require(saved.name=='Saved' and saved.resolve()==saved,'Expected a non-linked Saved directory')
        commands[sys.argv[1]](saved)
    elif '-SJLock' in ue.SystemLibrary.get_command_line():
        verify_saved(lock=True)
    elif '-SJHandoff' in ue.SystemLibrary.get_command_line():
        signature = verify_saved()
        world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
        def handoff():
            yield from framing.wait_for_collision(world)
            framing.export(world,sj.load_layout(),signature,ROOT/'Saved')
            ue.log(f'[SJ10] Handoff complete: {signature}')
        materials.run_preview(handoff())
    elif '-SJSurvey' in ue.SystemLibrary.get_command_line():
        # Optional scouting pass: a bounded list of [phase,eye,aim] records.
        # Only diagnostic filenames are generated. Never overwrite the checkpoint.
        out = ROOT/'Saved'/PREVIEWS/'Survey'
        require(out.resolve()==out,'Linked survey folder')
        survey = sj.read_json(out/'Lenses.json')['views']
        require(0<len(survey)<=128 and all(p in PHASES and len(e)==len(a)==3 for p,e,a in survey),
                'Invalid survey cameras')
        materials.run_preview(preview_frames(out,survey))
    elif '-SJPreview' in ue.SystemLibrary.get_command_line():
        out = ROOT/'Saved'/PREVIEWS
        out.mkdir(exist_ok=True,parents=True)
        (out/'complete.json').unlink(missing_ok=True)
        for phase in PHASES:
            for key,_,_ in views(phase):
                for channel in CHANNELS:
                    (out/f'{key}_{phase}_{channel}.png').unlink(missing_ok=True)
        materials.run_preview(preview_frames(out))
    else:
        assemble()
