"""Reopen the saved map and verify it against the tables: counts, bounds, meshes, materials, tags."""
from __future__ import annotations

import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))

import tables  # noqa: E402
from ue_util import FALLBACKS, MAP, load, log, retired_meshes  # noqa: E402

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


def check_precipitation(actors, expect):
    """Check saved bindings without calling the builder or mutating a material."""
    from tools.shuangjin.surface import shelter

    parent = load(f"{FALLBACKS}/M_CityWeatherSprites")
    roof = load(f"{shelter.TEX}/{shelter.NAME}")
    taps = [node.get_editor_property("texture") for node in ue.MaterialEditingLibrary.get_material_expressions(parent)
            if isinstance(node, ue.MaterialExpressionTextureSample)]
    expect("city precipitation does not read the new roof heights", roof in taps)
    expect("city precipitation still reads the inspection city's roof mask",
           not any(t and t.get_name() == "T_Shuangjin_Mask_InteriorDry" for t in taps))
    for kind in ("Rain", "Snow"):
        name = f"City{kind}Precipitation"
        system = load(f"{FALLBACKS}/NS_{name}")
        instance = load(f"{FALLBACKS}/MI_{name}")
        expect(f"{kind} does not use the city weather material", instance.get_editor_property("parent") == parent)
        emitters = [a for a in actors if a.actor_has_tag(f"Murim{kind}Vfx")]
        expect(f"{kind} does not use the city system",
               len(emitters) == 1 and emitters[0].niagara_component.get_asset() == system)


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


class Instances:
    """Every instanced mesh of the saved map: counts, places, stand-in materials and the bounds of the city without its vista."""

    def __init__(self, faults):
        self.faults = faults
        self.found, self.stand_in, self.empty = Counter(), Counter(), 0
        self.lo, self.hi, self.places = [1e12] * 3, [-1e12] * 3, defaultdict(list)

    def add(self, actor):
        for comp in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
            if isinstance(actor, ue.MurimBerthActor):
                continue
            mesh = comp.get_editor_property("static_mesh")
            if mesh is None or comp.get_instance_count() == 0:
                self.empty += 1
                continue
            self.found[mesh.get_name()] += comp.get_instance_count()
            self.places[mesh.get_name()].extend(saved_places(comp))
            for index in range(comp.get_num_materials()):
                self.check_material(mesh, index, comp.get_material(index))
            if not actor.get_folder_path().__str__().startswith("City/Vista"):
                self.grow(*actor.get_actor_bounds(False))

    def check_material(self, mesh, index, material):
        if material is None:
            self.faults.append(f"{mesh.get_name()} slot {index} has no material")
        elif mesh.get_editor_property("nanite_settings").enabled and (
                material.get_base_material().get_editor_property("shading_model")
                == ue.MaterialShadingModel.MSM_SINGLE_LAYER_WATER):
            self.faults.append(f"{mesh.get_name()} draws water through Nanite")
        elif material.get_path_name().startswith(FALLBACKS):
            self.stand_in[material.get_name().removeprefix("MI_StandIn_")] += 1

    def grow(self, centre, extent):
        for i, (c, e) in enumerate(zip(centre.to_tuple(), extent.to_tuple())):
            self.lo[i], self.hi[i] = min(self.lo[i], c - e), max(self.hi[i], c + e)


def check_lights(rows, actors, expect):
    """Practical lights, interior fills and the shadow lights among them. Returns the practical lights and how many cast shadows."""
    urban = [a for a in actors if a.actor_has_tag("MurimUrbanLight")]
    fills = [a for a in actors if a.actor_has_tag("MurimLowTierInteriorFill")]
    shadowed = sum(a.light_component.get_editor_property("cast_shadows") for a in urban)
    lamps = [r for r in rows if r["kind"] != "Fill"]
    wanted_fills = sum(r["kind"] == "Fill" and r.get("owner", "City") != "City" for r in rows)
    nominated = sum(bool(r.get("shadow")) for r in lamps)
    expect(f"{len(urban)} of {len(lamps)} practical lights", len(urban) == len(lamps))
    expect(f"{len(fills)} of {wanted_fills} interior fills", len(fills) == min(24, wanted_fills))
    expect(f"{shadowed} shadow lights from {nominated} nominations", shadowed == min(32, nominated))
    return urban, shadowed


def main():
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level(MAP):
        raise RuntimeError(f"Cannot open {MAP}")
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
    seen = Instances(faults)
    for actor in everything:
        seen.add(actor)
    found, stand_in = seen.found, seen.stand_in
    wanted = Counter(r["mesh"] for r in data["mesh"])
    expect(f"instances differ: {dict((wanted - found) + (found - wanted))}", wanted == found)
    expect(f"{seen.empty} empty batches", not seen.empty)
    astray = misplaced(data["mesh"], seen.places)
    expect(f"{sum(astray.values())} placements differ from the tables: {dict(list(astray.items())[:8])}", not astray)
    faults.extend(bounds_faults(*table_bounds(data["mesh"], stock), seen.lo, seen.hi))
    doors = [a for a in everything if isinstance(a, ue.MurimDoorActor)]
    want_doors = len(data["doors"])
    expect(f"doors {len(doors)} of {want_doors}", len(doors) == want_doors)
    tags = Counter(str(t) for a in everything for t in a.tags)
    for tag in ("MurimSun", "MurimMoon", "MurimHeightFog", "MurimRainVfx", "MurimSnowVfx", "MurimValleyMist"):
        expect(f"{tag} appears {tags[tag]} times", tags[tag] == 1)
    expect("no fog pockets", tags["MurimLocalFog"] > 0)
    check_precipitation(everything, expect)
    check_runoff(data["effects"], expect)
    for actor in everything:
        if isinstance(actor, ue.LocalFogVolume):
            scale = actor.get_actor_scale3d()
            expect(f"{actor.get_actor_label()} is not uniform", abs(scale.x - scale.y) + abs(scale.x - scale.z) < 1e-3)
    urban, shadowed = check_lights(data["lights"], everything, expect)
    expect(f"{sum(stand_in.values())} stand-in material assignments", not stand_in)
    log(f"inspect: {len(everything)} actors, {sum(found.values())} instances of {len(found)} meshes, {len(doors)} doors, "
        f"{tags['MurimBerth']} berths, {len(urban)} practical lights ({shadowed} shadowed)")
    if found:
        log("inspect: city bounds m " + " ".join(f"{a / 100:.0f}..{b / 100:.0f}" for a, b in zip(seen.lo, seen.hi)))
    for slot, count in stand_in.most_common():
        ue.log_warning(f"[SJX] STAND-IN material {slot} on {count} components")
    for text in faults:
        ue.log_error("[SJX] inspect: " + text)
    if not faults:
        log("inspect: PASS")
