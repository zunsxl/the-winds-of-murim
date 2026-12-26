"""Reopen the saved map and verify it against the tables: counts, bounds, meshes, materials, tags."""
from __future__ import annotations

from collections import Counter

import unreal as ue

import tables
from ue_util import FALLBACKS, MAP, log, retired_meshes


def main():
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError(f"Cannot open {MAP}")
    data, problems = tables.read()
    stock = tables.manifest_rows()
    everything = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
    faults, found, stand_in, empty = [], Counter(), Counter(), 0

    def expect(text, ok):
        if not ok:
            faults.append(text)

    expect(f"{len(problems)} table faults: {tables.summary(problems, 5)}", not problems)
    retired = retired_meshes(stock)
    expect(f"{len(retired)} imported meshes have no manifest row: {retired[:8]}", not retired)
    lo, hi = [1e12] * 3, [-1e12] * 3
    for actor in everything:
        for comp in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
            if isinstance(actor, ue.MurimBerthActor):
                continue
            mesh = comp.get_editor_property("static_mesh")
            if mesh is None or comp.get_instance_count() == 0:
                empty += 1
                continue
            found[mesh.get_name()] += comp.get_instance_count()
            for index in range(comp.get_num_materials()):
                material = comp.get_material(index)
                if material is None:
                    faults.append(f"{mesh.get_name()} slot {index} has no material")
                elif mesh.get_editor_property("nanite_settings").enabled and (
                        material.get_base_material().get_editor_property("shading_model")
                        == ue.MaterialShadingModel.MSM_SINGLE_LAYER_WATER):
                    faults.append(f"{mesh.get_name()} draws water through Nanite")
                elif material.get_path_name().startswith(FALLBACKS):
                    stand_in[material.get_name().removeprefix("MI_StandIn_")] += 1
            if not actor.get_folder_path().__str__().startswith("City/Vista"):
                centre, extent = actor.get_actor_bounds(False)
                for i, (c, e) in enumerate(zip(centre.to_tuple(), extent.to_tuple())):
                    lo[i], hi[i] = min(lo[i], c - e), max(hi[i], c + e)
    wanted = Counter(r["mesh"] for r in data["mesh"])
    expect(f"instances differ: {dict((wanted - found) + (found - wanted))}", wanted == found)
    expect(f"{empty} empty batches", not empty)
    doors = [a for a in everything if isinstance(a, ue.MurimDoorActor)]
    want_doors = len(data["doors"])
    expect(f"doors {len(doors)} of {want_doors}", len(doors) == want_doors)
    tags = Counter(str(t) for a in everything for t in a.tags)
    for tag in ("MurimSun", "MurimMoon", "MurimHeightFog", "MurimRainVfx", "MurimSnowVfx", "MurimValleyMist"):
        expect(f"{tag} appears {tags[tag]} times", tags[tag] == 1)
    expect("no fog pockets", tags["MurimLocalFog"] > 0)
    for actor in everything:
        if isinstance(actor, ue.LocalFogVolume):
            scale = actor.get_actor_scale3d()
            expect(f"{actor.get_actor_label()} is not uniform", abs(scale.x - scale.y) + abs(scale.x - scale.z) < 1e-3)
    urban = [a for a in everything if a.actor_has_tag("MurimUrbanLight")]
    shadowed = sum(a.light_component.get_editor_property("cast_shadows") for a in urban)
    expect(f"{shadowed} shadow lights", shadowed <= 32)
    log(f"inspect: {len(everything)} actors, {sum(found.values())} instances of {len(found)} meshes, {len(doors)} doors, "
        f"{tags['MurimBerth']} berths, {len(urban)} practical lights ({shadowed} shadowed)")
    if found:
        log("inspect: city bounds m " + " ".join(f"{a / 100:.0f}..{b / 100:.0f}" for a, b in zip(lo, hi)))
    for slot, count in stand_in.most_common():
        ue.log_warning(f"[SJX] STAND-IN material {slot} on {count} components")
    for text in faults:
        ue.log_error("[SJX] inspect: " + text)
    if not faults:
        log("inspect: PASS")
