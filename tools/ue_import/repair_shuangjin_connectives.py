"""Scoped SJ0214 repair. Run assemble_shuangjin.py --compile Saved, then
--plan Saved, lint and run run_ue_steps.py --steps sj-connectives.
Reimport the lookout paving and weather masks before loading the resident actors.
Then run the Shuangjin PCGWorldPartitionBuilder pass documented in
assemble_shuangjin.py and reopen with sj-lock before the survey.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble_shuangjin as city
import import_shuangjin_assets as batch
import build_shuangjin_materials_vfx as materials
import unreal as ue

STREET = 'SM_Street_D6_Connections'
SITES = {'CONN_D2_098', 'CONN_D2_099', 'CONN_D3_107', 'CONN_D4_114', 'CONN_D6_123'}
SHOPS = {'BLD_D1_055', 'BLD_D1_059', 'BLD_D1_064', 'BLD_D3_037',
         'BLD_D3_042', 'BLD_D6_016', 'BLD_D6_023'}


def reimport_lookout():
    batch.begin_editor_step()
    textures, meshes = batch.manifest()
    city.require(batch.CITY_SURFACES, 'Use -SJCitySurfaces to preserve Core')
    batch.import_textures({k: textures[k] for k in (batch.DRY, 'T_Shuangjin_Mask_PavingExclude')}, True)
    item, nanite, row = meshes[STREET]
    if not batch.source_matches(STREET, item):
        ue.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
        batch.import_mesh(STREET, item, nanite, row)
    mesh = city.load(item.ue_package_dir + '/' + STREET)
    slots = batch.legacy.get_static_mesh_slot_names(mesh)
    paths = [materials.binding(row, slot)[0] for slot in slots]
    for i, path in enumerate(paths):
        mesh.set_material(i, city.load(path))
    batch.tune_reduction(mesh, row, nanite, ue.DynamicMesh(), True)
    batch.sj.validate_editor_readback(mesh, row=row, materials=[p+'.'+p.rsplit('/', 1)[1] for p in paths])
    batch.check_mesh(mesh, item, nanite, row, batch.geometry(row)[0])
    batch.save(mesh)
    ue.log(f'[SJ10] {STREET} LOD0 {mesh.get_num_triangles(0)}, slots {slots}')


def move_cover(snapshot, layout, rows, catalog):
    # Runtime rain queries use both the resident volume and cooked fallback.
    key = 'COV_CONN_D6_123'
    _, lo, hi = next(r for r in city.cover_records(layout) if r[0]['id'] == key)
    volume, = [a for a in snapshot if isinstance(a, ue.MurimInteriorShelterVolume) and key in a.tags]
    volume.modify()
    volume.set_actor_location((lo+hi)*.5, False, True)
    fallback, = [a for a in snapshot if isinstance(a, ue.MurimCityFallbackDataActor)]
    boxes = list(fallback.get_editor_property('fallback_cover_boxes'))
    box, = [b for b in boxes if b.id == key]
    city.props(box, min_cm=lo, max_cm=hi)
    fallback.modify()
    city.props(fallback, fallback_cover_boxes=boxes)
    city.verify_cover(snapshot, layout)

    # Keep both eave sources on the relocated roof and landing, and
    # the adjacent stall's incense on its refitted support.
    batches = city.local_batches(layout, rows, catalog)
    arrays = ue.NiagaraDataInterfaceArrayFunctionLibrary
    for kind in ('Drip', 'Splash', 'Incense'):
        actor, = [a for a in snapshot if isinstance(a, ue.NiagaraActor)
                  and 'SJ_'+kind in a.tags and 'D6' in a.tags]
        comp = actor.niagara_component
        points = [ue.Vector(*p) for p, _ in batches[6, kind]]
        previous = arrays.get_niagara_array_position(comp, 'User.SourceLocations')
        if all((a-b).length() < .01 for a,b in zip(previous, points, strict=True)):
            continue
        actor.modify()
        comp.modify()
        arrays.set_niagara_array_position(comp, 'User.SourceLocations', points)
    city.verify_dynamic(snapshot, layout, rows, catalog)


def refresh_paving_exclusions(snapshot, sites):
    # Replay the same point streams as a full build. Moving the paved area
    # changes the bank candidates and the clearances for trees and rocks.
    graph = city.load(city.shared.PCG_DIR + '/' + city.PCG)
    sources = {str(n.get_editor_property('node_title')): n.get_settings()
               for n in graph.get_editor_property('nodes')}
    for i, (name, points) in enumerate(sorted(sites.items())):
        if name in {'Rock_Boulder_01', 'Rock_Boulder_02', 'Rock_Scree_01',
                    'Tree_Pine_02', 'Tree_Willow_01'}:
            sources[name].modify()
            city.props(sources[name], points_to_create=city.foliage_points(i, points))
    city.save_asset(graph, city.PCG)
    volume, = [a for a in snapshot if isinstance(a, ue.PCGVolume)]
    volume.modify()
    city.props(volume.get_editor_property('pcg_component'), activated=True)


def main():
    layout, catalog, rows, sites, signature = city.read_plan(city.ROOT / 'Saved')
    reimport_lookout()
    level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    city.require(level.load_level(city.MAP), 'Cannot load city')
    world = ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()
    snapshot = list(city.actors())
    dirty = city.foreign_dirty()
    trim = city.fit_stops(world, layout, catalog, snapshot, False)
    components = {
        (str(tag), str(comp.get_editor_property('component_tags')[0])): comp
        for actor in snapshot for tag in actor.tags if str(tag).startswith('SJSector_')
        for comp in actor.get_components_by_class(ue.HierarchicalInstancedStaticMeshComponent)
    }
    move_cover(snapshot, layout, rows, catalog)
    returns = {k+'_Sp_01_Return' for k in SHOPS}
    updated = set()
    for _, owner, label, (name, _, _, _), items in city.groups(rows, catalog):
        for i, item in enumerate(items):
            key = item['id']
            if not (key in SITES or key in returns or item['supportId'] in returns
                    or key.startswith('SCN_D6_16_Item_')
                    or item['ownerId'] in SHOPS and key.endswith('_Sp_01_Light')):
                continue
            comp = components[owner, label]
            city.require(comp.get_editor_property('static_mesh').get_name() == name
                         and comp.get_instance_count() == len(items), key + ' stale batch')
            if key.endswith('_Light'):
                pos = comp.get_instance_transform(i, world_space=True).translation
                if (pos-ue.Vector(*item['locationCm'])).length() < .1:
                    continue
            comp.get_owner().modify()
            comp.modify()
            xf = ue.Transform(location=ue.Vector(*item['locationCm']), rotation=ue.Rotator(yaw=item['yawDeg']))
            city.require(comp.update_instance_transform(i, xf, True, True, True), key + ' update failed')
            updated.add(key)
    city.require(SITES | returns <= updated, 'Incomplete site assembly')
    city.verify_cells(snapshot, rows | trim, catalog)
    refresh_paving_exclusions(snapshot, sites)
    city.audit_dirty(dirty)
    city.require(level.save_current_level(), 'Cannot save site owners')
    ue.log(f'[SJ10] Saved {len(updated)} connective and dressing transforms: {signature}')


if __name__ == '__main__':
    main()
