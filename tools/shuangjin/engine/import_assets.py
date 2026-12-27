"""Import every staged mesh listed in Staging/Crossings/Manifest into /Game/Shuangjin/Meshes/<Group>.

Run through run.py. Only changed files are imported: the ledger in Saved/Crossings keeps a hash of each source and of
the settings that shape the asset. Slots bind by name to /Game/Shuangjin/Materials/MI_<Slot>, or to a flat stand-in
until the surface library has that instance, and rebind on the next run once it exists.

For a targeted rebuild, pass exact stems, e.g. run.py import --names SM_SouthArch_Body,SM_SouthArch_Deck.
The optional --groups filter further narrows the selection. Every requested name must match within it.
"""
from __future__ import annotations

import hashlib
import json
import os

import unreal as ue

from tools.shuangjin.common.preview import TONES
from ue_util import (CITY, FALLBACKS, MATERIALS, MESHES, ROOT, STAGE, assets, create, disk_file, exists, load, log,
                     props, save)

REVISION = 7  # raise when the settings below change, so every mesh is rebuilt
LEDGER = ROOT / "Saved/Crossings/imported.json"
BACKUP = ROOT / "Saved/Crossings/replaced"
COLLISION_TRIANGLES = 15000  # kept in the fallback of a complex-collision mesh
BATCH_MESHES, BATCH_TRIANGLES = 48, 3_000_000
LEAFY = ("Leaf_", "Grass_", "Reed")
NO_DF_PLANTS = ("SM_Grass_", "SM_Weed", "SM_Fern", "SM_Litter_", "SM_Joint_Weed")


def selection(key):
    raw = os.environ.get(key, "")
    if not raw:
        return ()
    values = tuple(v.strip() for v in raw.split(","))
    if "" in values:
        raise RuntimeError(f"{key}: empty item in mesh selection")
    return values


def rows(groups=(), names=()):
    """Resolve the entire request before setting aside a single existing asset."""
    selected, seen_groups = {}, set()
    for path in sorted((STAGE / "Manifest").glob("*.json")):
        if groups and path.stem not in groups:
            continue
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as error:
            raise RuntimeError(f"Unreadable manifest {path.name}: {error}") from error
        for row in manifest["meshes"]:
            group, name = row["group"], row["name"]
            if group != path.stem:
                raise RuntimeError(f"{path.name}: wrong group {group} for {name}")
            seen_groups.add(group)
            if (not groups and group == "Proof") or (names and name not in names):
                continue
            if name in selected:
                raise RuntimeError(f"Duplicate mesh name: {name}")
            if row["file"] != f"Meshes/{group}/{name}.fbx" or not (STAGE / row["file"]).is_file():
                raise RuntimeError(f"{name}: missing or mismatched source {row['file']}")
            selected[name] = row
    missing_groups = sorted(set(groups) - seen_groups)
    missing_names = sorted(set(names) - selected.keys())
    if missing_groups or missing_names:
        raise RuntimeError(f"Unmatched mesh selection: groups {missing_groups}, names {missing_names}")
    if not selected:
        raise RuntimeError("No meshes selected from the staged manifests")
    return list(selected.values())


def nanite(row):
    """Water uses the single layer water model, which Nanite cannot draw, except opaque container water."""
    return row["nanite"] and (
        "Water" not in row["slots"] or slot_material("Water", row["group"]).endswith("/MI_Water_Container")
    )


def distance_field_scale(row):
    """Voxel density against the default of one per 5 cm. A scale of 1 or less caps an axis at 128 voxels.

    A 15 m house then resolves about 11 cm, enough for a 20 cm wall. Keeping bridges and walls at 0.85 avoids 256^3
    distance-field bloat, and vista or small groundcover plants skip distance fields entirely.
    """
    if row["group"] == "Vista" or row["name"].startswith(NO_DF_PLANTS):
        return 0.0
    size = max(b - a for a, b in zip(row["min"], row["max"]))
    if any(s.startswith(LEAFY) for s in row["slots"]):
        return 0.3
    if size > 25:
        return 0.85 if row["group"] in ("Bridges", "Walls") else 0.6
    if size > 4:
        return 0.6
    return 0.8 if size > 1 else 0.4


def signature(row, source):
    raw = source.read_bytes()
    start = max(raw.find(b"GlobalSettings"), 0)  # The header holds the export time.
    shape = json.dumps([REVISION, nanite(row), row["collision"], row["slots"], distance_field_scale(row)])
    return hashlib.sha256(raw[start:] + shape.encode()).hexdigest()


def options():
    ui = ue.FbxImportUI()
    props(ui, import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False,
          import_animations=False, automated_import_should_detect_type=False,
          mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH)
    # Blender writes centimetre scale on the node and a Y-up rotation. Scene conversion turns that into (x, -y, z) * 100.
    props(ui.static_mesh_import_data, combine_meshes=True, auto_generate_collision=False, one_convex_hull_per_ucx=True,
          remove_degenerates=True, generate_lightmap_u_vs=False, build_nanite=False, convert_scene=True,
          force_front_x_axis=False, convert_scene_unit=False, import_uniform_scale=1.0, transform_vertex_to_absolute=True,
          distance_field_resolution_scale=0.0, vertex_color_import_option=ue.VertexColorImportOption.REPLACE,
          normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
          normal_generation_method=ue.FBXNormalGenerationMethod.MIKK_T_SPACE)
    return ui


def set_aside(path):
    """Replacing a Nanite mesh with hulls in place trips an engine assertion, so the old package moves out first."""
    old = disk_file(path)
    if not old.is_file():
        return
    if ue.find_object(None, f"{path}.{old.stem}") is not None:
        raise RuntimeError(f"{path} is already loaded. Run the import before opening the city map.")
    BACKUP.mkdir(parents=True, exist_ok=True)
    old.replace(BACKUP / old.name)
    ue.AssetRegistryHelpers.get_asset_registry().scan_modified_asset_files([path])


def stand_ins(slots):
    """One flat parameter material and an instance per slot, toned like the Blender previews."""
    missing = sorted(s for s in slots if not exists(f"{MATERIALS}/MI_{s}"))
    if not missing:
        return
    edit = ue.MaterialEditingLibrary
    base = create(FALLBACKS, "M_StandIn", ue.Material, ue.MaterialFactoryNew())
    if not edit.get_material_property_input_node(base, ue.MaterialProperty.MP_BASE_COLOR):
        tone = edit.create_material_expression(base, ue.MaterialExpressionVectorParameter, -300, 0)
        props(tone, parameter_name="Tone", default_value=ue.LinearColor(.18, .18, .18, 1))
        rough = edit.create_material_expression(base, ue.MaterialExpressionScalarParameter, -300, 200)
        props(rough, parameter_name="Rough", default_value=.8)
        edit.connect_material_property(tone, "", ue.MaterialProperty.MP_BASE_COLOR)
        edit.connect_material_property(rough, "", ue.MaterialProperty.MP_ROUGHNESS)
        props(base, two_sided=True)
        for usage in (ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, ue.MaterialUsage.MATUSAGE_NANITE):
            edit.set_material_usage(base, usage)
        edit.recompile_material(base)
        save(base)
    for slot in missing:
        name = "MI_StandIn_" + slot
        if exists(f"{FALLBACKS}/{name}"):
            continue
        inst = create(FALLBACKS, name, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
        edit.set_material_instance_parent(inst, base)
        tone = TONES.get(slot, (.06, .1, .03))
        edit.set_material_instance_vector_parameter_value(inst, "Tone", ue.LinearColor(*tone, 1))
        edit.set_material_instance_scalar_parameter_value(inst, "Rough", .15 if slot == "Water" else .8)
        save(inst)
    log(f"stand-in materials for {len(missing)} slots: {', '.join(missing)}")


GROUP_MATERIALS = {
    ("Terrain", "Earth"): "MI_Ground_Blend",  # G and B paint gravel and turf there, not wear and moss.
    ("Houses", "Stone_Rubble"): "MI_Rubble_Wall",  # Flat house plinths need drawn joints. Others model stones.
    ("Trade", "Water"): "MI_Water_Container",
    ("Furniture", "Water"): "MI_Water_Container",
    ("Street", "Water"): "MI_Water_Container",
}


def slot_material(slot, group=""):
    own = GROUP_MATERIALS.get((group, slot))
    if own and exists(f"{MATERIALS}/{own}"):
        return f"{MATERIALS}/{own}"
    path = f"{MATERIALS}/MI_{slot}"
    return path if exists(path) else f"{FALLBACKS}/MI_StandIn_{slot}"


def slot_paths(mesh, row):
    """Material path per slot, in slot order. Slots are matched by name, never by position."""
    names = [str(s.get_editor_property("material_slot_name")) for s in mesh.get_editor_property("static_materials")]
    strange = set(names) - set(row["slots"])
    if strange:
        raise RuntimeError(f"{row['name']}: unexpected material slots {sorted(strange)}")
    return {name: slot_material(name, row["group"]) for name in names}


def setup(mesh, row, bound):
    out, leafy = ue.MurimMeshSetup(), any(s.startswith(LEAFY) for s in row["slots"])
    props(out, mesh=mesh, nanite=nanite(row), foliage=leafy, complex_collision=row["collision"] == "complex",
          fallback_share=min(1.0, COLLISION_TRIANGLES / row["triangles"]) if row["collision"] == "complex" else 0.0,
          distance_field_scale=distance_field_scale(row), materials=[load(p) for p in bound.values()])
    return out


def check(mesh, row):
    """The axis contract on every asset: Blender (x, y, z) metres become Unreal (x, -y, z) centimetres."""
    box = mesh.get_bounding_box()
    lo, hi = row["min"], row["max"]
    want = (lo[0] * 100, -hi[1] * 100, lo[2] * 100, hi[0] * 100, -lo[1] * 100, hi[2] * 100)
    got = (box.min.x, box.min.y, box.min.z, box.max.x, box.max.y, box.max.z)
    if max(abs(a - b) for a, b in zip(want, got)) > 1.0:
        inside = all(g >= w - 1 for g, w in zip(got[:3], want[:3])) and all(g <= w + 1 for g, w in zip(got[3:], want[3:]))
        off = sum(abs(a - b) > 1.0 for a, b in zip(want, got))
        if inside and off == 1:  # The manifest counts loose vertices, which the export drops.
            ue.log_warning(f"[SJX] {row['name']}: one side is shorter than its manifest row")
            return
        raise RuntimeError(f"{row['name']}: bounds {[round(v, 1) for v in got]} should be {[round(v, 1) for v in want]}")


def import_task(row, source):
    folder = f"{MESHES}/{row['group']}"
    set_aside(f"{folder}/{row['name']}")
    task = ue.AssetImportTask()
    props(task, filename=source.as_posix(), destination_path=folder, destination_name=row["name"], automated=True,
          replace_existing=True, save=False, options=options())
    return task


def import_batch(items, ledger, failures):
    """Import raw, configure all, build all once in parallel, then verify and save. items: (row, source, digest)."""
    tasks = [import_task(row, source) for row, source, _ in items]
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
    editor, ready, setups = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem), [], []
    for task, (row, _, digest) in zip(tasks, items):
        try:
            mesh = next((o for o in task.get_objects() if isinstance(o, ue.StaticMesh)), None)
            if mesh is None:
                raise RuntimeError(f"{row['name']}: Unreal imported nothing")
            expected = f"{MESHES}/{row['group']}/{row['name']}.{row['name']}"
            if mesh.get_path_name() != expected:
                raise RuntimeError(f"Expected {expected}, imported {mesh.get_path_name()}")
            bound = slot_paths(mesh, row)
            setups.append(setup(mesh, row, bound))
            ready.append((mesh, row, digest, bound))
        except RuntimeError as error:  # One bad mesh must not hold up the rest of the city.
            failures.append(str(error))
    ue.MurimCityAssemblyLibrary.set_up_meshes(setups)
    for mesh, row, digest, bound in ready:
        try:
            check(mesh, row)
            hulls = editor.get_convex_collision_count(mesh)
            if row["collision"] == "hulls" and hulls != row["hulls"]:
                raise RuntimeError(f"{row['name']}: {hulls} of {row['hulls']} hulls arrived")
            save(mesh)
            ledger[f"{MESHES}/{row['group']}/{row['name']}"] = {"hash": digest, "bound": bound}
        except RuntimeError as error:
            failures.append(str(error))
    LEDGER.write_text(json.dumps(ledger, indent=0, sort_keys=True), encoding="utf-8")


def read_ledger():
    return json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.is_file() else {}


def main():
    wanted = rows(selection("SJX_GROUPS"), selection("SJX_NAMES"))
    ue.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    ledger = read_ledger()
    force = bool(os.environ.get("SJX_FORCE"))
    stand_ins({s for r in wanted for s in r["slots"]})
    counts, failures, queue = {"imported": 0, "rebound": 0, "current": 0}, [], []
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    for row in wanted:
        path, source = f"{MESHES}/{row['group']}/{row['name']}", STAGE / row["file"]
        digest, entry = signature(row, source), ledger.get(path, {})
        if force or entry.get("hash") != digest or not disk_file(path).is_file():
            ledger.pop(path, None)
            queue.append((row, source, digest))
        elif any(slot_material(slot, row["group"]) != bound for slot, bound in entry["bound"].items()):
            mesh = load(path)
            entry["bound"] = slot_paths(mesh, row)
            for index, material in enumerate(entry["bound"].values()):
                mesh.set_material(index, load(material))
            save(mesh)
            counts["rebound"] += 1
        else:
            counts["current"] += 1
    log(f"{len(queue)} meshes to import, {counts}")
    while queue:
        batch, triangles = [], 0
        while queue and len(batch) < BATCH_MESHES and triangles < BATCH_TRIANGLES:
            batch.append(queue.pop(0))
            triangles += batch[-1][0]["triangles"]
        before = len(ledger)  # Queued entries were removed above. Only verified saves put them back.
        import_batch(batch, ledger, failures)
        counts["imported"] += len(ledger) - before
        ue.SystemLibrary.collect_garbage()
        log(f"imported {counts['imported']}, {len(queue)} to go")
    LEDGER.write_text(json.dumps(ledger, indent=0, sort_keys=True), encoding="utf-8")
    log(f"import {counts} of {len(wanted)} listed meshes")
    for text in failures:
        ue.log_warning("[SJX] IMPORT PROBLEM " + text)
    if failures:
        raise RuntimeError(f"{len(failures)} mesh imports failed. First failure: {failures[0]}")
