"""The things of the residents as meshes of their own: SM_SJ2_NN_Key_Left, _Right and _Load, and the four shared ones.

    python -B tools/dcc/resident_moves/things_meshes.py                 # write the files, import, read back
    python -B tools/dcc/resident_moves/things_meshes.py files|import|verify [--ids 1 7 | --shared]

`files` needs SciPy (the previewer's Python). A thing is the same triangles, UVs, dyes and normals as on the body, taken from the
delivered FBX files by the rule of the surfaces, in the bind pose of the whole person, and wears the same material instances.
Level 0 is the full mesh and level 1 the most reduced one. Records go to Staging/Characters/Residents/things.json.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import traceback

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'Saved/ResidentMoves/things'
PLAN = OUT / 'plan.json'
READ = OUT / 'read.json'
RECORD = ROOT / 'Staging/Characters/Residents/things.json'
RULES = ROOT / 'tools/ue_import/resident_fits/aside.json'
PEOPLE = '/Game/Characters/Residents'
SHARED = f'{PEOPLE}/Shared'
SURFACES = f'{PEOPLE}/Surfaces'
THINGS = 'Left', 'Right', 'Load'
# Unreal drops the shadow of anything smaller than 4% of its distance. A tray in the hand is, the person who holds it is not, so its
# shadow would vanish as it leaves the body. Every thing claims the room of a person, and changes its level where the body does.
ROOM = 100.             # cm, radius of the bounds
FAR, FARTHER = 1600., {3: 2400., 24: 3200.}     # cm, as in import_residents.py
VENV = ROOT / 'Saved/ResidentMoves/venv/Scripts/python.exe'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# Files -------------------------------------------------------------------------------------------------------------------

def sorted_out(rule, rest, chart):
    """0 for what stays and 1, 2 or 3 for Left, Right and Load. Ropes go with the load."""
    import numpy as np
    import things_surface
    out = np.where(things_surface.taken(rule, rest, chart), 3, 0)
    for box in rule['boxes']:
        out[(out > 0) & things_surface.inside(rest, box)] = THINGS.index(box['what']) + 1
    out[things_surface.hit(chart, rule['charts'])] = 3
    return out


def person_files(i):
    """Write the files of one person's things and tell what they hold."""
    import numpy as np
    import things_fbx as fbx
    import things_surface
    rule = json.loads(RULES.read_text(encoding='utf8'))['residents'][str(i)]
    stem = f'SK_SJ2_{i:02d}_{rule["key"]}'
    rows = {}
    for level, folder in ((0, 'FBX'), (1, 'LOD2')):
        slots = {k: c for k, c in fbx.level(stem, folder).items() if k not in things_surface.BARE and not k.startswith(rule['key'])}
        what = {k: sorted_out(rule, c.rest, c.detail - c.main).reshape(-1, 3) for k, c in slots.items()}
        for n, name in enumerate(THINGS, 1):
            mine = {f'M_SJ2_{k}': fbx.Corners(*(getattr(c, f)[np.repeat((what[k] == n).all(1), 3)] for f in fbx.Corners.__dataclass_fields__))
                    for k, c in sorted(slots.items())}
            mine = {k: c for k, c in mine.items() if len(c.rest)}
            if not mine:
                continue
            asset = f'SM_SJ2_{i:02d}_{rule["key"]}_{name}'
            path = OUT / f'{asset}_{level}.fbx'
            fbx.write(path, asset, mine)
            every = np.concatenate([c.rest for c in mine.values()])
            row = rows.setdefault(asset, dict(asset=f'{PEOPLE}/{rule["key"]}/{asset}', id=i, key=rule['key'], what=name, levels=[], uvs=2,
                                              source=f'Staging/Characters/ShuangjinR2/FBX/{stem}.fbx'))
            row['levels'].append(dict(file=path.relative_to(ROOT).as_posix(), triangles=len(every) // 3, slots=list(mine),
                                      low=every.min(0).round(3).tolist(), high=every.max(0).round(3).tolist()))
    return list(rows.values())


def shared_files():
    import numpy as np
    import things_fbx as fbx
    import things_shared
    rows = []
    for name, build in things_shared.BUILD.items():
        slots = things_shared.corners(build())
        path = OUT / f'SM_SJ2_{name}_0.fbx'
        fbx.write(path, f'SM_SJ2_{name}', slots)
        every = np.concatenate([c.rest for c in slots.values()])
        rows.append(dict(asset=f'{SHARED}/SM_SJ2_{name}', id=0, key='Shared', what=name, uvs=2, origin=things_shared.ORIGIN[name],
                         source='tools/dcc/resident_moves/things_shared.py',
                         levels=[dict(file=path.relative_to(ROOT).as_posix(), triangles=len(every) // 3, slots=list(slots),
                                      low=every.min(0).round(3).tolist(), high=every.max(0).round(3).tolist())]))
    return rows


def files(ids, shared):
    from concurrent.futures import ProcessPoolExecutor
    OUT.mkdir(parents=True, exist_ok=True)
    rows = {r['asset']: r for r in json.loads(PLAN.read_text(encoding='utf8'))} if PLAN.is_file() else {}
    rows = {k: r for k, r in rows.items() if r['id'] not in ids and not (shared and r['id'] == 0)}
    with ProcessPoolExecutor(4) as pool:
        for found in pool.map(person_files, ids):
            rows.update({r['asset']: r for r in found})
    rows.update({r['asset']: r for r in shared_files()} if shared else {})
    PLAN.write_text(json.dumps(sorted(rows.values(), key=lambda r: (r['id'], r['asset'])), indent=1), encoding='utf8')
    for r in rows.values():
        print(r['asset'].rsplit('/', 1)[1], [level['triangles'] for level in r['levels']], ' '.join(s.removeprefix('M_SJ2_') for s in r['levels'][0]['slots']))
    return 0


# Launching -----------------------------------------------------------------------------------------------------------------

def launch(step, ids, shared):
    import things_unreal
    return things_unreal.run(__file__, dict(step=step, ids=ids, shared=shared), OUT / f'{step}.log', '-nullrhi')


def record():
    """What the second session read, with the hashes of the sources and the assets."""
    rows = json.loads(READ.read_text(encoding='utf8'))
    for r in rows:
        r['sourceSha256'] = digest(ROOT / r['source'])
        asset = ROOT / 'Content' / (r['asset'].removeprefix('/Game/') + '.uasset')
        r['assetSha256'], r['bytes'] = digest(asset), asset.stat().st_size
    head = dict(schemaVersion=1, about='Written by tools/dcc/resident_moves/things_meshes.py', rulesSha256=digest(RULES))
    RECORD.write_text(json.dumps(dict(head, things=rows), indent=1) + '\n', encoding='utf8', newline='\n')
    print(len(rows), 'things,', round(sum(r['bytes'] for r in rows) / 2 ** 20, 1), 'MiB')


def main(arguments):
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('steps', nargs='*', default=[], help='files, import, verify. All without a name')
    parser.add_argument('--ids', type=int, nargs='+')
    parser.add_argument('--shared', action='store_true')
    parser.add_argument('--trial', action='store_true', help='read back only these and write no record')
    a = parser.parse_args(arguments)
    steps = a.steps or ['files', 'import', 'verify']
    ids, shared = a.ids or ([] if a.shared else list(range(1, 25))), a.shared or not a.ids
    if 'files' in steps:
        if sys.executable.lower() != str(VENV).lower() and VENV.is_file() and steps != ['files']:
            chosen = [*(['--ids', *map(str, ids)] if ids else []), *(['--shared'] if shared else [])]
            subprocess.run([str(VENV), '-B', __file__, 'files', *chosen], check=True)
        else:
            files(ids, shared)
    if 'import' in steps and not launch('import', ids, shared):
        return 1
    if 'verify' in steps:                                   # a fresh session reads what was saved, all of it
        if not launch('verify', ids if a.trial else list(range(1, 25)), shared if a.trial else True):
            return 1
        if not a.trial:
            record()
    return 0


# Everything below runs inside Unreal -----------------------------------------------------------------------------------

def say(text):
    ue.log('[THINGS] ' + text)


def worn(row):
    """{slot: material} of a thing: the instances of the body, or those that all residents share."""
    slots = row['levels'][0]['slots']
    if row['id'] == 0:
        found = {s: ue.load_asset(f'{SURFACES}/MI_{s.removeprefix("M_").replace("SJ2_", "R2_")}') for s in slots}
    else:
        body = ue.load_asset(f'{PEOPLE}/{row["key"]}/SK_SJ2_{row["id"]:02d}_{row["key"]}')
        on = {str(m.material_slot_name): m.material_interface for m in body.materials}
        found = {s: on.get(s) for s in slots}
    if missing := [s for s, m in found.items() if m is None]:
        raise RuntimeError(f'{row["asset"]} has no material for {missing}')
    return found


def quiet(row):
    """The slots that throw no shadow on the body, so none here."""
    if row['id'] == 0:
        return set()
    path = ROOT / f'tools/dcc/shuangjin_r2/cast/{row["id"]:02d}/engine.json'
    return set(json.loads(path.read_text(encoding='utf8')).get('Mesh', {}).get('NoShadow', [])) if path.is_file() else set()


def spare(row):
    """How far the bounds reach beyond the full mesh on every side, in cm."""
    half = [(b - a) / 2. for a, b in zip(row['levels'][0]['low'], row['levels'][0]['high'])]
    low, high = 0., ROOM
    for _ in range(40):
        middle = (low + high) / 2.
        low, high = (middle, high) if math.hypot(*(h + middle for h in half)) < ROOM else (low, middle)
    return round(high, 1) if math.hypot(*half) < ROOM else 0.


def far(row, mesh):
    """The screen size at which the body shows its most reduced level, for a thing with these bounds."""
    import import_residents
    return import_residents.screen_size(mesh.get_bounds().sphere_radius, FARTHER.get(row['id'], FAR))


def bring(row):
    folder, name = row['asset'].rsplit('/', 1)
    if ue.EditorAssetLibrary.does_asset_exist(row['asset']):
        ue.EditorAssetLibrary.delete_asset(row['asset'])
        ue.SystemLibrary.collect_garbage()
    ui = ue.FbxImportUI()
    ui.set_editor_properties(dict(automated_import_should_detect_type=False, import_materials=False, import_textures=False, import_as_skeletal=False,
                                  import_mesh=True, import_animations=False, mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH))
    ui.static_mesh_import_data.set_editor_properties(dict(
        convert_scene=True, convert_scene_unit=True, force_front_x_axis=False, import_uniform_scale=1., combine_meshes=True, auto_generate_collision=False,
        generate_lightmap_u_vs=False, build_nanite=False, remove_degenerates=False, import_mesh_lods=False,
        vertex_color_import_option=ue.VertexColorImportOption.REPLACE,
        normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS))
    task = ue.AssetImportTask()
    task.set_editor_properties(dict(filename=str(ROOT / row['levels'][0]['file']), destination_path=folder, destination_name=name, automated=True, save=False,
                                    replace_existing=True, options=ui))
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    mesh, = [o for o in task.get_objects() if isinstance(o, ue.StaticMesh)]
    editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem)
    for level, more in enumerate(row['levels'][1:], 1):
        if editor.import_lod(mesh, level, str(ROOT / more['file'])) != level:
            raise RuntimeError(f'{name} lost level {level}')
    for level in range(len(row['levels'])):
        build = editor.get_lod_build_settings(mesh, level)
        build.set_editor_properties(dict(recompute_normals=False, recompute_tangents=row['id'] == 0, use_mikk_t_space=True, remove_degenerates=False,
                                         use_full_precision_u_vs=True, generate_lightmap_u_vs=False, distance_field_resolution_scale=0.))
        editor.set_lod_build_settings(mesh, level, build)
    more = ue.Vector(*[spare(row)] * 3)
    mesh.set_editor_properties(dict(positive_bounds_extension=more, negative_bounds_extension=more))
    materials, bare = worn(row), quiet(row)
    for k, entry in enumerate(mesh.static_materials):
        mesh.set_material(k, materials[str(entry.material_slot_name)])
    for level in range(len(row['levels'])):
        for section in range(mesh.get_num_sections(level)):
            slot = str(mesh.static_materials[editor.get_lod_material_slot(mesh, level, section)].material_slot_name)
            editor.enable_section_cast_shadow(mesh, slot not in bare, level, section)
    mesh.set_editor_property('light_map_resolution', 4)
    ue.AutomationLibrary.finish_loading_before_screenshot()      # every change above builds the mesh, and a build forgets the distances
    if len(row['levels']) > 1 and not editor.set_lod_screen_sizes(mesh, [1., far(row, mesh)]):
        raise RuntimeError(f'{name} takes no distances for its levels')
    ue.EditorAssetLibrary.save_loaded_asset(mesh, only_if_is_dirty=False)
    return mesh


def plain(row, mesh, editor):
    """Shadows as on the body, no collision, no Nanite."""
    wrong = []
    dark = {str(mesh.static_materials[editor.get_lod_material_slot(mesh, k, n)].material_slot_name) for k in range(editor.get_lod_count(mesh))
            for n in range(mesh.get_num_sections(k)) if not editor.is_section_cast_shadow_enabled(mesh, k, n)}
    if dark != quiet(row) & set(row['levels'][0]['slots']):
        wrong.append(f'throws no shadow from {sorted(dark)}')
    if editor.get_collision_complexity(mesh) != ue.CollisionTraceFlag.CTF_USE_DEFAULT or editor.get_simple_collision_count(mesh):
        wrong.append('has collision')
    if mesh.get_editor_property('nanite_settings').get_editor_property('enabled'):
        wrong.append('is a Nanite mesh')
    return wrong


def faults(row, mesh):
    """What the saved mesh has that its files have not, and what is read back for the record."""
    editor, wrong = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem), []
    count = editor.get_lod_count(mesh)
    triangles = [mesh.get_num_triangles(k) for k in range(count)]
    # Unreal drops triangles without an area.
    for k, level in enumerate(row['levels']):
        if k >= count or not .995 * level['triangles'] <= triangles[k] <= level['triangles']:
            wrong.append(f'has {triangles} triangles instead of {[one["triangles"] for one in row["levels"]]}')
    box, more = mesh.get_bounding_box(), spare(row)
    low, high = [v + more for v in box.min.to_tuple()], [v - more for v in box.max.to_tuple()]
    if mesh.get_bounds().sphere_radius < ROOM - .5:
        wrong.append(f'has bounds of {mesh.get_bounds().sphere_radius} cm and loses its shadow')
    if count > 1 and abs(editor.get_lod_screen_sizes(mesh)[1] / far(row, mesh) - 1.) > .01:
        wrong.append(f'changes its level at {editor.get_lod_screen_sizes(mesh)}')
    right_low, right_high = row['levels'][0]['low'], row['levels'][0]['high']           # the bounds are those of the full mesh
    if max(abs(a - b) for a, b in zip((*low, *high), (*right_low, *right_high))) > .02:
        wrong.append(f'lies in {low} {high} instead of {right_low} {right_high}')
    wrong += plain(row, mesh, editor)
    materials = {str(m.material_slot_name): m.material_interface.get_path_name().split('.')[0] for m in mesh.static_materials}
    for slot, look in worn(row).items():
        if materials.get(slot) != look.get_path_name().split('.')[0]:
            wrong.append(f'wears {materials.get(slot)} on {slot}')
    return wrong, dict(asset=row['asset'], id=row['id'], key=row['key'], what=row['what'], **({'origin': row['origin']} if 'origin' in row else {}),
                       source=row['source'], triangles=triangles, boundsRadiusCm=round(mesh.get_bounds().sphere_radius, 1), lowCm=[round(v, 2) for v in low], highCm=[round(v, 2) for v in high], materials=materials)


def inside():
    try:
        sys.path.insert(0, str(ROOT / 'tools/ue_import'))
        job = json.loads(os.environ['THINGS_JOB'])
        rows = [r for r in json.loads(PLAN.read_text(encoding='utf8')) if r['id'] in job['ids'] or (job['shared'] and r['id'] == 0)]
        read, wrong = [], []
        ue.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
        for row in rows:
            mesh = bring(row) if job['step'] == 'import' else ue.load_asset(row['asset'])
            bad, found = faults(row, mesh)
            wrong += [f'{row["asset"]} {text}' for text in bad]
            read.append(found)
            if job['step'] == 'verify' and len(rows) < 8:
                say(f'{row["asset"]} {found["triangles"]} {[str(v) for v in ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem).get_lod_screen_sizes(mesh)]}')
        if wrong:
            raise RuntimeError('; '.join(wrong[:12]))
        if job['step'] == 'verify':
            READ.write_text(json.dumps(read), encoding='utf8')
        say(f'{job["step"]} {len(read)} things')
        say('COMPLETE')
    except Exception:  # Unreal exits with 0 here, so the launcher reads the log
        ue.log_error('[THINGS] failed\n' + traceback.format_exc())


try:
    import unreal as ue
except ImportError:
    ue = None

if __name__ == '__main__':
    if ue:
        inside()
    else:
        raise SystemExit(main(sys.argv[1:]))
