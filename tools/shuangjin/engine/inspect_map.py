"""Reopen the saved map and verify it against the tables: counts, bounds, meshes, materials, tags."""
from __future__ import annotations

import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))

import tables  # noqa: E402
from ue_util import FALLBACKS, MAP, ensure_sublevels_loaded, load, log, retired_meshes  # noqa: E402

PLACE_CM, TURN_DEG, SCALE, BOUNDS_CM = 1., .2, .005, 100.  # bounds allow for tilted props


def quaternion(row):
    """The table's yaw, pitch and roll as FRotator::Quaternion turns them into x, y, z, w."""
    halves = [math.radians(row.get(key, 0.)) / 2 for key in ("roll", "pitch", "yaw")]
    (sr, cr), (sp, cp), (sy, cy) = ((math.sin(a), math.cos(a)) for a in halves)
    return (cr * sp * sy - sr * cp * cy, -cr * sp * cy - sr * cp * sy,
            cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy)


def turned(a, b):
    """Degrees between two rotations. q and -q are the same one."""
    gap = min(math.dist(a, b), math.dist(a, [-v for v in b]))
    return math.degrees(4 * math.asin(min(1., gap / 2)))


def same_place(place, at, rotation, scale):
    return (math.dist(place[0], at) <= PLACE_CM and turned(place[1], rotation) <= TURN_DEG
            and all(abs(got - want) <= SCALE * max(1., abs(want)) for got, want in zip(place[2], scale)))


def misplaced(rows, instances):
    """mesh -> placements without a saved instance at that spot, rotation and size. Each instance answers for one row.

    An instance is ((x, y, z), quaternion, scale).
    """
    grids = {}
    for mesh, places in instances.items():
        grid = grids[mesh] = defaultdict(list)
        for place in places:
            grid[tuple(math.floor(v / 4) for v in place[0])].append(place)
    missing = Counter()
    for row in rows:
        grid, at, rotation, scale = grids.get(row["mesh"], {}), row["at"], quaternion(row), row.get("scale", 1)
        scale = scale if isinstance(scale, list) else [scale] * 3
        near = [(cell, p) for cell in ((math.floor(at[0] / 4) + i, math.floor(at[1] / 4) + j, math.floor(at[2] / 4) + k)
                                       for i in (0, -1, 1) for j in (0, -1, 1) for k in (0, -1, 1)) if cell in grid
                for p in grid[cell]
                if same_place(p, at, rotation, scale)]
        if near:
            cell, place = min(near, key=lambda c: math.dist(c[1][0], at))
            grid[cell].remove(place)
        else:
            missing[row["mesh"]] += 1
    return dict(missing)


def table_bounds(rows, stock):
    """The city's box in centimetres, from the tables and the mesh manifests. The far vista is outside it."""
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for row in rows:
        if row["group"] == "Vista":
            continue
        info, scale = stock[row["mesh"]], row.get("scale", 1)
        sx, sy, sz = scale if isinstance(scale, list) else [scale] * 3
        a = math.radians(row.get("yaw", 0.))
        c, s = math.cos(a), math.sin(a)
        corners = [(x * sx, -y * sy) for x in (info["min"][0], info["max"][0]) for y in (info["min"][1], info["max"][1])]
        spans = ([x * c - y * s for x, y in corners], [x * s + y * c for x, y in corners],
                 [info["min"][2] * sz, info["max"][2] * sz])
        for i, span in enumerate(spans):
            lo[i], hi[i] = min(lo[i], row["at"][i] + 100 * min(span)), max(hi[i], row["at"][i] + 100 * max(span))
    return lo, hi


def bounds_faults(want_lo, want_hi, lo, hi):
    return [f"city bounds {side} {axis} at {got / 100:.1f} m, tables give {want / 100:.1f} m"
            for side, wants, gots in (("low", want_lo, lo), ("high", want_hi, hi))
            for axis, want, got in zip("XYZ", wants, gots) if not abs(got - want) <= BOUNDS_CM]


def saved_places(comp):
    for index in range(comp.get_instance_count()):
        place = comp.get_instance_transform(index, True)
        turn = place.rotation
        yield place.translation.to_tuple(), (turn.x, turn.y, turn.z, turn.w), place.scale3d.to_tuple()


def _check_shelter_material(parent, roof, label, expect):
    taps = [node.get_editor_property("texture") for node in ue.MaterialEditingLibrary.get_material_expressions(parent)
            if isinstance(node, ue.MaterialExpressionTextureSample)]
    expect(f"{label} does not read the new roof heights", roof in taps)
    expect(f"{label} still reads the inspection city's roof mask",
           not any(t and t.get_name() == "T_Shuangjin_Mask_InteriorDry" for t in taps))
    expect(f"{label} material still sets unused Niagara ribbon usage",
           not parent.get_editor_property("used_with_niagara_ribbons"))


def check_precipitation(actors, expect):
    """Check saved bindings without calling the builder or mutating a material."""
    from tools.shuangjin.surface import shelter

    parent = load(f"{FALLBACKS}/M_CityWeatherSprites")
    roof = load(f"{shelter.TEX}/{shelter.NAME}")
    _check_shelter_material(parent, roof, "city precipitation", expect)
    for kind, tag in (("RainPrecipitation", "MurimRainVfx"), ("SnowPrecipitation", "MurimSnowVfx"),
                      ("ValleyMist", "MurimValleyMist"), ("SunlitMotes", "MurimSunlitMotesVfx"),
                      ("Fireflies", "MurimFirefliesVfx")):
        name = f"City{kind}"
        system = load(f"{FALLBACKS}/NS_{name}")
        instance = load(f"{FALLBACKS}/MI_{name}")
        expect(f"{kind} does not use the city weather material", instance.get_editor_property("parent") == parent)
        emitters = [a for a in actors if a.actor_has_tag(tag)]
        expect(f"{kind} does not use the city system",
               len(emitters) == 1 and emitters[0].niagara_component.get_asset() == system)
    splash_parent = load(f"{FALLBACKS}/M_CityRainSplashRipple")
    _check_shelter_material(splash_parent, roof, "city splash ripple", expect)
    splash_instance = load(f"{FALLBACKS}/MI_CityRainRipple")
    expect("MI_CityRainRipple does not use M_CityRainSplashRipple",
           splash_instance.get_editor_property("parent") == splash_parent)
    splash_system = load(f"{FALLBACKS}/NS_CitySplash")
    splashes = [a for a in actors if a.actor_has_tag("SJ_Splash")]
    expect("no SJ_Splash actors in map", bool(splashes))
    expect("SJ_Splash does not use NS_CitySplash",
           bool(splashes) and all(a.niagara_component.get_asset() == splash_system for a in splashes))


def check_runoff(rows, expect):
    """Read the city effect separately. The level deliberately keeps the shared drain as fallback."""
    import assemble
    import particles

    sites = particles.bank_outlets(rows, 2 * assemble.SECTOR_CM, assemble.MAX_EFFECT_SITES)
    system = load(particles.RUNOFF_SYSTEM)
    material = load(particles.RUNOFF_MATERIAL)
    expect("bank runoff recipe differs from the outlets",
           ue.EditorAssetLibrary.get_metadata_tag(system, "SJXSource") == particles.runoff_signature(sites))
    expect("bank runoff material has lost its droplet glints", isinstance(
        ue.MaterialEditingLibrary.get_material_property_input_node(material, ue.MaterialProperty.MP_EMISSIVE_COLOR),
        ue.MaterialExpressionParticleColor))
    component = ue.new_object(ue.NiagaraComponent)
    component.set_asset(system)
    arrays = ue.NiagaraDataInterfaceArrayFunctionLibrary
    for name, values, expected in (
            ("positions", arrays.get_niagara_array_position(component, "User.SourceLocations"), sites),
            ("extents", arrays.get_niagara_array_vector(component, "User.SourceExtents"), [[30, 30, 30]] * len(sites))):
        expect(f"bank outlet {name} do not match the placement table",
               len(values) == len(expected) and all(math.dist((p.x, p.y, p.z), q) < .01 for p, q in zip(values, expected)))


def instanced_batches(actors):
    """(actor, mesh, component) for every instanced batch outside the berths. The mesh can be None."""
    return [(actor, comp.get_editor_property("static_mesh"), comp)
            for actor in actors if not isinstance(actor, ue.MurimBerthActor)
            for comp in actor.get_components_by_class(ue.InstancedStaticMeshComponent)]


def material_fault(mesh, slot, material):
    if material is None:
        return f"{mesh.get_name()} slot {slot} has no material"
    if mesh.get_editor_property("nanite_settings").enabled and (
            material.get_base_material().get_editor_property("shading_model")
            == ue.MaterialShadingModel.MSM_SINGLE_LAYER_WATER):
        return f"{mesh.get_name()} draws water through Nanite"
    return None


def check_materials(batches, expect):
    """Returns the stand-in materials still in use, with the number of slots each one fills."""
    stand_in = Counter()
    for _, mesh, comp in batches:
        for slot in range(comp.get_num_materials()):
            material = comp.get_material(slot)
            fault = material_fault(mesh, slot, material)
            expect(fault, fault is None)
            if fault is None and material.get_path_name().startswith(FALLBACKS):
                stand_in[material.get_name().removeprefix("MI_StandIn_")] += 1
    return stand_in


def drawn_bounds(batches):
    """The box around everything drawn in the city, in centimetres. The far vista is outside it."""
    lo, hi = [1e12] * 3, [-1e12] * 3
    for actor, _, _ in batches:
        if str(actor.get_folder_path()).startswith("City/Vista"):
            continue
        centre, extent = actor.get_actor_bounds(False)
        for i, (c, e) in enumerate(zip(centre.to_tuple(), extent.to_tuple())):
            lo[i], hi[i] = min(lo[i], c - e), max(hi[i], c + e)
    return lo, hi


def check_counts(rows, batches, expect):
    """Returns the number of saved instances of each mesh."""
    wanted, found = Counter(r["mesh"] for r in rows), Counter()
    for _, mesh, comp in batches:
        found[mesh.get_name()] += comp.get_instance_count()
    expect(f"instances differ: {dict((wanted - found) + (found - wanted))}", wanted == found)
    return found


def check_places(rows, batches, expect):
    places = defaultdict(list)
    for _, mesh, comp in batches:
        places[mesh.get_name()].extend(saved_places(comp))
    astray = misplaced(rows, places)
    expect(f"{sum(astray.values())} placements differ from the tables: {dict(list(astray.items())[:8])}", not astray)


def check_tags(actors, expect):
    """Returns how often each actor tag appears."""
    tags = Counter(str(t) for a in actors for t in a.tags)
    for tag in ("MurimSun", "MurimMoon", "MurimHeightFog", "MurimRainVfx", "MurimSnowVfx", "MurimValleyMist"):
        expect(f"{tag} appears {tags[tag]} times", tags[tag] == 1)
    expect("no fog pockets", tags["MurimLocalFog"] > 0)
    return tags


def check_fog_volumes(actors, expect):
    for actor in actors:
        if isinstance(actor, ue.LocalFogVolume):
            scale = actor.get_actor_scale3d()
            expect(f"{actor.get_actor_label()} is not uniform", abs(scale.x - scale.y) + abs(scale.x - scale.z) < 1e-3)


def check_lights(rows, actors, expect):
    """Returns the number of practical lights and how many of them cast shadows."""
    urban = [a for a in actors if a.actor_has_tag("MurimUrbanLight")]
    fills = [a for a in actors if a.actor_has_tag("MurimLowTierInteriorFill")]
    shadowed = sum(a.light_component.get_editor_property("cast_shadows") for a in urban)
    lamps = [r for r in rows if r["kind"] not in ("Fill", "Window")]
    wanted_fills = sum(r["kind"] == "Fill" and r.get("owner", "City") != "City" for r in rows)
    nominated = sum(bool(r.get("shadow")) for r in lamps)
    expect(f"{len(urban)} of {len(lamps)} practical lights", len(urban) == len(lamps))
    expect(f"{len(fills)} of {wanted_fills} interior fills", len(fills) == min(24, wanted_fills))
    expect(f"{shadowed} shadow lights from {nominated} nominations", shadowed == min(32, nominated))
    windows = [r for r in rows if r["kind"] == "Window"]
    spots = [a for a in actors if a.actor_has_tag("MurimWindowLight") and isinstance(a, ue.SpotLight)]
    expect(f"{len(spots)} of {len(windows)} window lights", len(spots) == len(windows))
    by_position = {tuple(round(v, 1) for v in a.get_actor_location().to_tuple()): a for a in spots}
    for row in windows:
        spot = by_position.get(tuple(row["at"]))
        yaw, pitch, outer = row["cone"]
        if spot is None:
            expect(f"missing window light at {row['at']}", False)
            continue
        rotation = spot.get_actor_rotation()
        comp = spot.light_component
        expect(f"misdirected window light at {row['at']}",
               abs(math.remainder(rotation.yaw - yaw, 360)) < TURN_DEG and abs(rotation.pitch - pitch) < TURN_DEG
               and abs(comp.get_editor_property("outer_cone_angle") - outer) < TURN_DEG
               and abs(comp.get_editor_property("attenuation_radius") - row["radius"]) < PLACE_CM)
    return len(urban), shadowed


def main():
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError(f"Cannot open {MAP}")
    ensure_sublevels_loaded()
    data, problems = tables.read()
    stock = tables.manifest_rows()
    everything = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
    faults = []

    def expect(text, ok):
        if not ok:
            faults.append(text)

    expect(f"{len(problems)} table faults: {tables.summary(problems, 5)}", not problems)
    retired = retired_meshes(stock)
    expect(f"{len(retired)} imported meshes have no manifest row: {retired[:8]}", not retired)
    batches = instanced_batches(everything)
    drawn = [batch for batch in batches if batch[1] is not None and batch[2].get_instance_count()]
    stand_in = check_materials(drawn, expect)
    found = check_counts(data["mesh"], drawn, expect)
    empty = len(batches) - len(drawn)
    expect(f"{empty} empty batches", not empty)
    check_places(data["mesh"], drawn, expect)
    lo, hi = drawn_bounds(drawn)
    faults.extend(bounds_faults(*table_bounds(data["mesh"], stock), lo, hi))
    doors = sum(isinstance(a, ue.MurimDoorActor) for a in everything)
    want_doors = len(data["doors"])
    expect(f"doors {doors} of {want_doors}", doors == want_doors)
    tags = check_tags(everything, expect)
    check_precipitation(everything, expect)
    check_runoff(data["effects"], expect)
    check_fog_volumes(everything, expect)
    lit, shadowed = check_lights(data["lights"], everything, expect)
    expect(f"{sum(stand_in.values())} stand-in material assignments", not stand_in)
    log(f"inspect: {len(everything)} actors, {sum(found.values())} instances of {len(found)} meshes, {doors} doors, "
        f"{tags['MurimBerth']} berths, {lit} practical lights ({shadowed} shadowed)")
    if found:
        log("inspect: city bounds m " + " ".join(f"{a / 100:.0f}..{b / 100:.0f}" for a, b in zip(lo, hi)))
    for slot, count in stand_in.most_common():
        ue.log_warning(f"[SJX] STAND-IN material {slot} on {count} components")
    for text in faults:
        ue.log_error("[SJX] inspect: " + text)
    if not faults:
        log("inspect: PASS")
