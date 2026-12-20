"""Scoped SJ0214 repair. Run assemble_shuangjin.py --compile Saved, then
--plan Saved, lint and run run_ue_steps.py --steps sj-connectives.
Reimport the shared span and save the map with the two sites' resident actors.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble_shuangjin as city
import import_shuangjin_assets as batch
import build_shuangjin_materials_vfx as materials
import unreal as ue

SPAN = 'SM_Conn_OverheadSpan_13'
SITES = {'CONN_D4_112', 'CONN_D5_053'}


def reimport_span():
    batch.begin_editor_step()
    item, nanite, row = batch.manifest()[1][SPAN]
    ue.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
    batch.import_mesh(SPAN, item, nanite, row)
    mesh = city.load(item.ue_package_dir + '/' + SPAN)
    slots = batch.legacy.get_static_mesh_slot_names(mesh)
    paths = [materials.binding(row, slot)[0] for slot in slots]
    for i, path in enumerate(paths):
        mesh.set_material(i, city.load(path))
    batch.tune_reduction(mesh, row, nanite, ue.DynamicMesh(), True)
    batch.sj.validate_editor_readback(mesh, row=row, materials=[p+'.'+p.rsplit('/', 1)[1] for p in paths])
    batch.check_mesh(mesh, item, nanite, row, batch.geometry(row)[0])
    batch.save(mesh)
    ue.log(f'[SJ10] {SPAN} LODs {[mesh.get_num_triangles(i) for i in range(3)]}, slots {slots}')


def main():
    layout, catalog, rows, _, signature = city.read_plan(city.ROOT / 'Saved')
    reimport_span()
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
    updated = set()
    for _, owner, label, (name, _, _, _), items in city.groups(rows, catalog):
        for i, item in enumerate(items):
            if item['ownerId'] not in SITES:
                continue
            comp = components[owner, label]
            key = item['id']
            city.require(comp.get_editor_property('static_mesh').get_name() == name
                         and comp.get_instance_count() == len(items), key + ' stale batch')
            comp.get_owner().modify()
            comp.modify()
            xf = ue.Transform(location=ue.Vector(*item['locationCm']), rotation=ue.Rotator(yaw=item['yawDeg']))
            city.require(comp.update_instance_transform(i, xf, True, True, True), key + ' update failed')
            updated.add(key)
    city.require(SITES <= updated and len(updated) == 11, 'Incomplete site assembly')
    city.verify_cells(snapshot, rows | trim, catalog)
    city.audit_dirty(dirty)
    city.require(level.save_current_level(), 'Cannot save site owners')
    ue.log(f'[SJ10] Saved {len(updated)} connective and dressing transforms: {signature}')


if __name__ == '__main__':
    main()
