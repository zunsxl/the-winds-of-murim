"""Build /Game/Maps/L_ShuangjinCrossings from the placement tables. Run through run.py. Every run starts from empty.

The input check rejects broken tables, absent referenced meshes and an incomplete survey before replacing the map.
"""
from __future__ import annotations

import json
import math
import random
from collections import Counter, defaultdict

import unreal as ue

import particles
import sky_material
import tables
from import_assets import nanite, slot_material
from tools.shuangjin.common.frame import load_city, ue as plan_to_ue
from ue_util import DETAIL_MAP, MAP, MATERIALS, MESHES, ROOT, exists, load, log, props, retired_meshes

DATA = ROOT / "Content/Data/Crossings"
LEGACY_LIGHTING = "/Game/Environment/Lighting"
LOCAL_VFX = "/Game/Environment/Shuangjin/Motion/NS_SJ_"
SECTOR_CM = 9000.0  # Legacy cell unit kept for effect_cells and runoff spacing.
NANITE_SECTOR_CM = 27000.0  # Nanite culls per cluster on GPU, so wider sectors cut component count safely.
HISM_SECTOR_CM = 18000.0  # Non-Nanite HISMs keep spatial culling per tree node within a 2x2 block sector.
VISTA_SECTOR_CM = 90000.0
COMPONENTS_PER_OWNER_MAIN = 10  # Keeps persistent container actor count > 100 (T_ENG_34) while cutting actors ~60x.
COMPONENTS_PER_OWNER_DETAIL = 16
DETAIL_CULL_MARGIN_CM = 2000.0  # 20 m safety margin beyond cull distance from the entire Title camera drift segment.
DEFAULT_TITLE_SEGMENT = ((-25500.0, 4700.0, 650.0), (-23300.0, 8100.0, 900.0))
MIN_INDIRECT_SIZE = {"Plants": 3.0, "Furniture": 2.0, "Trade": 2.0, "Street": 2.0}  # metres. Smaller pieces stay out of the distance field scene.
GROUNDCOVER_CULL_CAP = (
    ("SM_Grass_Patch", 7500),
    ("SM_Grass_Tall", 5000),
    ("SM_Fern", 5000),
    ("SM_Litter", 2500),
    ("SM_Shrub", 16000),
)
WINDBLOWN = ("Leaf_", "Grass_", "Reed", "Bark", "Cloth_", "Rope", "Straw")
PLANT_WINDBLOWN = ("Leaf_", "Grass_", "Reed", "Bark")
SWAY_PROP_GROUPS = frozenset(("Street", "Works", "Trade"))
SWAY_PROP_PREFIXES = (
    "SM_Noren_", "SM_Laundry_Line", "SM_Banner_Pole_", "SM_Stall_", "SM_Leanto_",
    "SM_Span_", "SM_Sail_Stand", "SM_Awning_", "SM_AwningFrame_", "SM_Sign_",
    "SM_Net_Stand", "SM_Blind_Bamboo", "SM_Sling_Empty", "SM_Spread_Ochre",
    "SM_Dye_Rack", "SM_Parasol_Open",
)
MAX_SHADOW_LIGHTS, MAX_FILL_LIGHTS = 32, 24
LAMP_SCALE = 0.24  # one calibration for every owner. Tables only say which lamp matters more.
MIN_KELVIN = 2950.0  # redder than this turns timber and plaster into one orange
PAPER_COVERS = ("SM_Awning_Paper",)
# Lamps that would light the blank wall of D4-35 without being in sight from the lane: owner, kind, plan spot, reach in cm.
# The room lamp stands right behind that wall and its bounce came through. The entry lamp hangs across the lane.
SHORT_LAMPS = (("D4-35", "Room", (342.66, 297.09), 250.0), ("D4-34", "Threshold", (351.24, 306.70), 520.0))
MIN_PLACEMENTS = 50000  # a table set smaller than this is a half-written one
MAX_EFFECT_SITES = 64  # per GPU batch
SHADOW_ORDER = ("Beacon", "Threshold", "Room", "Hearth", "Street")
VOLUMETRIC_LIGHT_KINDS = frozenset(("Threshold", "Street", "Beacon"))
LIGHT_DRAW_CM = {"Beacon": 60000, "Threshold": 11000, "Street": 11000, "Hearth": 3500, "Room": 4000, "Fill": 3500}
# Meshes without a row value: small wares drop out early, structures never.
CULL_BY_GROUP = {"Furniture": 4500, "Trade": 7000, "Street": 14000}
WATER_SETTING = {0: 3, 1: 1, 2: 0}  # berth row: sheltered inlet, harbour, open estuary
# Mist pockets on real water, plan metres and radius in metres. Uniform scale only: the renderer takes the largest axis.
POCKETS = (
    ("Inlet", 271.0, 249.0, 13.0), ("SouthArch", 168.6, 344.9, 24.0), ("SouthReach", 205.0, 322.0, 22.0),
    ("EastReach", 230.0, 262.0, 20.0), ("NorthCrossing", 140.4, 158.8, 26.0), ("NorthReach", 196.0, 172.0, 22.0),
    ("WestQuay", 34.0, 262.0, 38.0), ("Estuary", -20.0, 330.0, 40.0),
)
POCKET_SCALE_HEIGHT_M = 1.3


def actors():
    return ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()


def world():
    return ue.get_editor_subsystem(ue.UnrealEditorSubsystem).get_editor_world()


def spawn(cls, label, xyz=(0, 0, 0), yaw=0.0, folder="City", tags=()):
    actor = ue.get_editor_subsystem(ue.EditorActorSubsystem).spawn_actor_from_class(
        cls, ue.Vector(*xyz), ue.Rotator(yaw=yaw))
    if actor is None:
        raise RuntimeError(f"Could not spawn {label}")
    actor.set_actor_label(label)
    actor.set_folder_path(folder)
    actor.tags = list(tags)
    return actor


def fresh_map():
    changed = []
    for pkg, rel in ((MAP, "Content/Maps/L_ShuangjinCrossings.umap"),
                     (DETAIL_MAP, "Content/Maps/L_ShuangjinCrossings_Detail.umap")):
        disk = ROOT / rel
        if disk.is_file():
            keep = ROOT / "Saved/Crossings/replaced" / disk.name
            keep.parent.mkdir(parents=True, exist_ok=True)
            disk.replace(keep)
            changed.append(pkg)
    if changed:
        ue.AssetRegistryHelpers.get_asset_registry().scan_modified_asset_files(changed)
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).new_level(MAP, False):
        raise RuntimeError("Could not create the map")


# -- meshes ------------------------------------------------------------------------------------------------------------
def title_camera_segment():
    """World-space endpoints of the Title Screen ghost camera drift from GhostCameraConfig.json."""
    cfg_path = DATA / "GhostCameraConfig.json"
    if cfg_path.is_file():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        start = cfg.get("titleDriftStartPosCm")
        end = cfg.get("titleDriftEndPosCm")
        if isinstance(start, list) and isinstance(end, list) and len(start) == 3 and len(end) == 3:
            return tuple(float(v) for v in start), tuple(float(v) for v in end)
    return DEFAULT_TITLE_SEGMENT


def point_segment_distance(point, start, end):
    ab = (end[0] - start[0], end[1] - start[1], end[2] - start[2])
    ab2 = ab[0] * ab[0] + ab[1] * ab[1] + ab[2] * ab[2]
    if ab2 <= 1e-6:
        return math.dist(point, start)
    t = max(0.0, min(1.0, ((point[0] - start[0]) * ab[0] + (point[1] - start[1]) * ab[1]
                           + (point[2] - start[2]) * ab[2]) / ab2))
    closest = (start[0] + t * ab[0], start[1] + t * ab[1], start[2] + t * ab[2])
    return math.dist(point, closest)


def is_detail_placement(row, info, segment):
    """True when a placement is culled with >= 20 m margin from the entire Title camera path and safe to stream async."""
    if bool(row.get("fair", False)):
        return False  # Keep all MurimFairWeather actors in Persistent so weather subsystem binds 100% on boot.
    cull = int(row.get("cull", CULL_BY_GROUP.get(row["group"], 0)))
    if cull <= 0:
        return False
    scale = row.get("scale", 1)
    max_scale = max(scale) if isinstance(scale, list) else float(scale)
    radius_cm = 50.0 * max_scale * math.dist(info["min"], info["max"])
    return (point_segment_distance(row["at"], segment[0], segment[1]) - radius_cm) > (cull + DETAIL_CULL_MARGIN_CM)


def batch_sector(row, info, size):
    if size > 60:
        return (0, 0)
    if row["group"] == "Vista":
        step = VISTA_SECTOR_CM
    elif nanite(info):
        step = NANITE_SECTOR_CM
    else:
        step = HISM_SECTOR_CM
    return tuple(math.floor(v / step) for v in row["at"][:2])


def transform(row):
    scale = row.get("scale", 1)
    scale = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    return ue.Transform(location=ue.Vector(*row["at"]),
                        rotation=ue.Rotator(roll=row.get("roll", 0), pitch=row.get("pitch", 0), yaw=row.get("yaw", 0)),
                        scale=ue.Vector(*scale))


def wind_distance(info, dry=False, group="", name=""):
    """Trees sway to 65 m, low plants and outdoor hanging cloth to 30 m; rigid structures and props stand still."""
    if dry or group == "Vista" or name.startswith("SM_Litter_"):
        return 0
    slots = info["slots"]
    if group == "Plants":
        if any(s.startswith("Leaf_") or s == "Bark" for s in slots) and info["max"][2] - info["min"][2] > 2.5:
            return 6500
        return 3000 if any(s.startswith(PLANT_WINDBLOWN) for s in slots) else 0
    if group in SWAY_PROP_GROUPS and name.startswith(SWAY_PROP_PREFIXES):
        return 3000 if any(s.startswith(WINDBLOWN) for s in slots) else 0
    return 0


def mesh_cull_cm(row):
    cull = int(row.get("cull", CULL_BY_GROUP.get(row["group"], 0)))
    name = row["mesh"]
    for prefix, cap in GROUNDCOVER_CULL_CAP:
        if name.startswith(prefix):
            return cap if cull == 0 or cull > cap else cull
    return cull


def _spawn_packed_batches(batches, stock, per_owner, prefix):
    grouped = defaultdict(list)
    for key, items in sorted(batches.items()):
        group, name, fair, dark, dry, shadow, solid, cull, sector = key
        grouped[(group, fair)].append((key, items))
    actors_made = components_made = instances_made = 0
    for (group, fair), group_batches in sorted(grouped.items()):
        for chunk_idx, start in enumerate(range(0, len(group_batches), per_owner)):
            chunk = group_batches[start:start + per_owner]
            entries = []
            for local_idx, (key, items) in enumerate(chunk):
                _, name, _, dark, dry, shadow, solid, cull, sector = key
                size = items[0][1]
                options = ue.MurimBatchOptions()
                affect_indirect = group != "Vista" and size > MIN_INDIRECT_SIZE.get(group, 0.7)
                props(options, collision_profile="BlockAll" if solid else "NoCollision", cast_shadow=shadow,
                      dry=dry, dark_windows=dark, wind_distance_cm=wind_distance(stock[name], dry=dry, group=group, name=name),
                      cull_distance_cm=cull, affect_indirect=affect_indirect)
                custom = []
                for row, _ in items:
                    rng = random.Random(f"{name}/{row['at']}")
                    custom += [rng.random(), rng.uniform(.3, .7), rng.random()]
                entry = ue.MurimBatchEntry()
                comp_name = (f"{name}_{sector[0]}_{sector[1]}"
                             + ("_dry" if dry else "") + ("_dark" if dark else "")
                             + ("_fair" if fair else "") + f"_{local_idx}")
                props(entry, component_name=comp_name, mesh=load(f"{MESHES}/{group}/{name}"),
                      transforms=[transform(r) for r, _ in items], custom_data=custom, options=options)
                entries.append(entry)
                instances_made += len(items)
            label = f"{prefix}_{group}" + ("_Fair" if fair else "") + f"_{chunk_idx:03d}"
            container = ue.MurimCityAssemblyLibrary.spawn_instance_container(
                world(), label, f"City/{group}", entries)
            if container is None:
                raise RuntimeError(f"Could not build container {label}")
            container.tags = [group, "MurimFairWeather"] if fair else [group]
            actors_made += 1
            components_made += len(entries)
    return actors_made, components_made, instances_made


def meshes(rows, stock, occupied):
    segment = title_camera_segment()
    main_batches, detail_batches, missing = defaultdict(list), defaultdict(list), Counter()
    for row in rows:
        if not exists(f"{MESHES}/{row['group']}/{row['mesh']}"):
            missing[row["mesh"]] += 1
            continue
        info = stock[row["mesh"]]
        cull = mesh_cull_cm(row)
        solid = bool(row.get("solid", True)) and info["collision"] != "none"
        size = max(b - a for a, b in zip(info["min"], info["max"]))
        sector = batch_sector(row, info, size)
        # Only homes and shops carry window paper. A lot nobody sleeps or works in after dark keeps its panes black.
        dark = occupied is not None and row["group"] in ("Houses", "Landmarks") and row.get("owner") not in occupied
        fair = bool(row.get("fair", False))
        shadow = bool(row.get("shadow", True))
        if row["group"] == "Vista" and row["mesh"].startswith("SM_FarTree_") and math.hypot(row["at"][0], row["at"][1]) > 20000:
            shadow = False
        key = (row["group"], row["mesh"], fair, dark, bool(row.get("dry", False)), shadow, solid, cull, sector)
        target = detail_batches if is_detail_placement(row, info, segment) else main_batches
        target[key].append((row, size))

    main_actors, main_comps, main_inst = _spawn_packed_batches(
        main_batches, stock, COMPONENTS_PER_OWNER_MAIN, "City")
    det_actors = det_comps = det_inst = 0
    if detail_batches:
        if not ue.MurimCityAssemblyLibrary.create_streaming_sublevel(world(), DETAIL_MAP):
            raise RuntimeError(f"Could not create streaming sublevel {DETAIL_MAP}")
        try:
            det_actors, det_comps, det_inst = _spawn_packed_batches(
                detail_batches, stock, COMPONENTS_PER_OWNER_DETAIL, "Detail")
        finally:
            ue.MurimCityAssemblyLibrary.set_current_level_to_persistent(world())
    log(f"meshes: {main_inst} persistent ({main_comps} comps in {main_actors} containers), "
        f"{det_inst} detail ({det_comps} comps in {det_actors} containers)")
    return missing


# -- doors, berths, shelter --------------------------------------------------------------------------------------------
def doors(rows, stock):
    made, missing = 0, Counter()
    for row in rows:
        leaf_path = f"{MESHES}/{stock[row['leaf']]['group']}/{row['leaf']}"
        if not exists(leaf_path):
            missing[row["leaf"]] += 1
            continue
        variant, width = tables.VARIANTS[row["variant"]], float(row["width"])
        sliding, paired = variant == "SlidingLattice", variant in ("DoubleHinged", "CourtyardGate")
        # The actor's +Y is the outside. Hinged leaves start at the jamb on local x = 0 and swing toward -Y, inwards.
        yaw = row["yaw"] - 90.0
        along = ue.Vector(math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0)
        origin = ue.Vector(*row["at"]) - along * (0.0 if sliding else width / 2)
        actor = spawn(ue.MurimDoorActor, row["id"], (origin.x, origin.y, origin.z), yaw, "Doors", (variant, row["id"]))
        props(actor, door_id=row["id"], building_id=row["lot"], clear_opening_cm=width,
              hinge_sign=int(row.get("slide", 1)) if sliding else int(row.get("hinge", -1)))
        parts = {c.get_name(): c for c in actor.get_components_by_class(ue.SceneComponent)}
        leaf_mesh = load(leaf_path)
        for side in ("Primary", "Secondary"):
            parts[side + "LeafCollisionBox"].set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
            if side == "Secondary":
                parts["SecondaryLeafPivot"].set_visibility(paired, True)
                if not paired:
                    continue
                props(parts["SecondaryLeafPivot"], relative_location=ue.Vector(width, 0, 0),
                      relative_rotation=ue.Rotator(yaw=180))
            leaf = parts[side + "LeafMesh"]
            leaf.set_static_mesh(leaf_mesh)
            leaf.set_visibility(True)
            leaf.set_collision_profile_name("MurimDoorLeaf")
            leaf.set_collision_enabled(ue.CollisionEnabled.QUERY_AND_PHYSICS)
        made += 1
    log(f"doors: {made}")
    return missing


def berths(rows, stock):
    made, missing = 0, Counter()
    for row in rows:
        info = stock[row["mesh"]]
        path = f"{MESHES}/{info['group']}/{row['mesh']}"
        if not exists(path):
            missing[row["mesh"]] += 1
            continue
        size = [(b - a) * 100 for a, b in zip(info["min"], info["max"])]
        actor = spawn(ue.MurimBerthActor, row["id"], row["at"], row.get("yaw", 0), "Berths", ("MurimBerth", row["id"]))
        actor.assign_hull_mesh(load(path))
        ends = [ue.Vector(*row[key]) if key in row else ue.Vector(side * size[0] * .45, 0, info["max"][2] * 60)
                for key, side in (("lineA", -1), ("lineB", 1))]
        actor.set_explicit_socket_overrides(ends[0], ends[1], ue.Vector(0, 0, info["max"][2] * 100))
        place = actor.get_actor_transform()
        shore = [ue.Vector(*row[key]) if key in row else place.transform_location(end * 1.6)
                 for key, end in (("shoreA", ends[0]), ("shoreB", ends[1]))]
        actor.configure_berth(row["id"], WATER_SETTING.get(row.get("water", 1), 1), size[0] / 2, size[1] / 2,
                              max(80.0, size[2]), *shore)
        # The runtime's disc round the hull has no water material. City water draws its own foam.
        actor.get_editor_property("water_disturbance_collar").set_visibility(False)
        for side in ("a", "b"):
            actor.get_editor_property(f"mooring_line_{side}_mesh").set_material(0, load(slot_material("Rope")))
        made += 1
    log(f"berths: {made}")
    return missing


def page_rows(kind):
    """Rows of one kind from the runtime pages, or nothing when the survey has not written them."""
    root = DATA / "ShuangjinBuildings.json"
    if not root.is_file():
        ue.log_warning("[SJX] MISSING Content/Data/Crossings/ShuangjinBuildings.json, so no shelter volumes")
        return []
    out = []
    for part in json.loads(root.read_text(encoding="utf-8"))["parts"]:
        if part["kind"] == kind:
            page = DATA / f"SJ_{kind}_D{part['district']}_{part['page']:02d}.json"
            out += json.loads(page.read_text(encoding="utf-8"))["rows"]
    return out


def shelter(rows, lots):
    """One turned volume per building, plus a cooked copy of the grid's boxes in case the data pages are lost."""
    boxes = []
    for lot in lots:
        x, y, z = lot["centerCm"]
        (hx, hy), height = lot["footprintCm"][2], lot["storeys"] * 200.0
        volume = spawn(ue.MurimInteriorShelterVolume, "Dry_" + lot["id"], (x, y, z + height), lot["yawDeg"], "Shelter")
        props(volume, building_id=lot["id"], fog_suppression_alpha=1.0)
        volume.get_component_by_class(ue.BoxComponent).set_box_extent(ue.Vector(hx, hy, height))
    for row in rows:
        lo, hi = ue.Vector(*row["boxCm"][:3]), ue.Vector(*row["boxCm"][3:])
        box = ue.MurimCookedCoverBoxRecord()
        props(box, id=row["id"], min_cm=lo, max_cm=hi)
        boxes.append(box)
    if boxes:
        editor = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        editor.convert_actors([spawn(ue.Actor, "CoverFallback")], ue.MurimCityFallbackDataActor, "")
        keeper = next(a for a in actors() if isinstance(a, ue.MurimCityFallbackDataActor))
        revision = json.loads((DATA / "ShuangjinBuildings.json").read_text(encoding="utf-8"))["revision"]
        props(keeper, data_revision=revision, fallback_cover_boxes=boxes)
    log(f"shelter: {len(lots)} building volumes, {len(boxes)} grid boxes")


# -- light, effects, air -----------------------------------------------------------------------------------------------
def paper_lets_light_through():
    """Lumen takes a paper awning for a solid lid. Below it only lamp bounce is left, which stains the wall orange."""
    count = 0
    for actor in actors():
        for comp in actor.get_components_by_class(ue.InstancedStaticMeshComponent):
            mesh = comp.get_editor_property("static_mesh")
            if mesh and mesh.get_name() in PAPER_COVERS:
                props(comp, affect_distance_field_lighting=False, affect_dynamic_indirect_lighting=False)
                count += 1
    log(f"paper covers: {count} batches let the sky through")


def lights(rows):
    """Only the 32 strongest nominated lights keep shadows, taken in order of what they explain."""
    ranked = sorted((r for r in rows if r.get("shadow") and r["kind"] in SHADOW_ORDER),
                    key=lambda r: (SHADOW_ORDER.index(r["kind"]), -r["lumens"]))
    shadowed = {id(r) for r in ranked[:MAX_SHADOW_LIGHTS]}
    fills = made = 0
    for index, row in enumerate(rows):
        fill = row["kind"] == "Fill"
        if fill and row.get("owner", "City") == "City":
            continue  # An unshadowed lamp in the open street washes whole walls on Low. Its sky light is enough there.
        fills += fill
        if fill and fills > MAX_FILL_LIGHTS:
            continue
        name = f"{row['kind']}_{row.get('owner', 'City')}_{index}"
        actor = spawn(ue.PointLight, name, row["at"], 0, f"Lights/{row['kind']}",
                      ("MurimLowTierInteriorFill" if fill else "MurimUrbanLight",))
        comp = actor.light_component
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        comp.set_cast_shadows(id(row) in shadowed)
        reach = min([float(row["radius"])] + [limit for owner, kind, (e, s), limit in SHORT_LAMPS if (
            row.get("owner"), row["kind"]) == (owner, kind) and math.dist(plan_to_ue(e, s, 0)[:2], row["at"][:2]) < 30])
        props(comp, intensity_units=ue.LightUnits.LUMENS, use_temperature=True, temperature=max(MIN_KELVIN, float(row["kelvin"])),
              attenuation_radius=reach, source_radius=max(12.0, float(row.get("sourceRadius", 12))),
              max_draw_distance=float(LIGHT_DRAW_CM[row["kind"]]), max_distance_fade_range=1500.0,
              indirect_lighting_intensity=1.0,
              volumetric_scattering_intensity=.25 if row["kind"] in VOLUMETRIC_LIGHT_KINDS else 0.0)
        comp.set_light_color(ue.LinearColor(1, 1, 1, 1))
        comp.set_intensity(float(row["lumens"]) * (1.0 if fill else LAMP_SCALE))
        comp.set_visibility(False)  # The clock turns practical lights on.
        made += 1
    log(f"lights: {made}, {len(shadowed)} with shadows of {len(ranked)} nominated, {min(fills, MAX_FILL_LIGHTS)} Low fills")


def effects(rows, systems):
    arrays = ue.NiagaraDataInterfaceArrayFunctionLibrary
    flames = 0
    for index, row in enumerate(rows):
        if row["kind"] in ("Hearth", "Beacon"):
            system = "/Game/VFX/NS_" + ("HearthFlame" if row["kind"] == "Hearth" else "BeaconFlame")
            tag = "MurimHearthFlameVfx" if row["kind"] == "Hearth" else "MurimBeaconFlameVfx"
            actor = spawn(ue.NiagaraActor, f"Flame_{index}", row["at"], 0, "Effects", (tag,))
            actor.niagara_component.set_asset(load(system))
            props(actor.niagara_component, auto_activate=False, bounds_scale=2.0)
            actor.niagara_component.set_cull_distance(60000 if row["kind"] == "Beacon" else 6000)
            flames += 1
    batches = particles.effect_cells(rows, 2 * SECTOR_CM)
    count = 0
    for (kind, cell), sites in sorted(batches.items()):
        for start in range(0, len(sites), MAX_EFFECT_SITES):
            part = sites[start:start + MAX_EFFECT_SITES]
            half = [r.get("extent", (30, 30, 30)) for r in part]
            lo = [min(r["at"][i] - h[i] for r, h in zip(part, half)) for i in range(3)]
            hi = [max(r["at"][i] + h[i] for r, h in zip(part, half)) for i in range(3)]
            centre = [(a + b) / 2 for a, b in zip(lo, hi)]
            actor = spawn(ue.NiagaraActor, f"SJ_{kind}_{cell[0]}_{cell[1]}_{start}", centre, 0, "Effects", ("SJ_" + kind,))
            comp = actor.niagara_component
            props(comp, auto_activate=False)
            comp.set_asset(systems.get(kind) or load(LOCAL_VFX + kind))
            arrays.set_niagara_array_position(comp, "User.SourceLocations", [ue.Vector(*r["at"]) for r in part])
            arrays.set_niagara_array_vector(comp, "User.SourceExtents", [ue.Vector(*h) for h in half])
            comp.set_variable_float("User.SimulationSpeed", 1.0)
            comp.set_variable_float("User.SpawnRateScale", 1.0)
            comp.set_cull_distance((14000 if kind == "Chimney" else 4500) + math.dist(centre, hi))
            comp.modify()
            count += 1
    log(f"effects: {flames} flames, {sum(map(len, batches.values()))} sites in {count} batches")


def weather(systems):
    """Camera-tracked precipitation and seasonal systems, bound by tag."""
    for name, tag, at in (
            ("ValleyMist", "MurimValleyMist", (-3400, 4700, 80)), ("RainPrecipitation", "MurimRainVfx", (0, 0, 2400)),
            ("SnowPrecipitation", "MurimSnowVfx", (0, 0, 1900)), ("AutumnLeaves", "MurimAutumnLeavesVfx", (0, 0, 1900)),
            ("SpringBlossomPetals", "MurimBlossomPetalsVfx", (15900, -9500, 3200)),
            ("SunlitMotes", "MurimSunlitMotesVfx", (18000, -17000, 3400)),
            ("Fireflies", "MurimFirefliesVfx", (4600, -3000, 250))
            ):  # No wind streaks: white lines across the lanes. Cloth, leaves and rain slant show the wind here.
        actor = spawn(ue.NiagaraActor, "NS_" + name, at, 0, "Weather", (tag,))
        actor.niagara_component.set_asset(
            systems.get(name) or load("/Game/VFX/NS_" + name))
        props(actor.niagara_component, auto_activate=False, bounds_scale=8.0)


def sky(clouds):
    """Authoring values only. The runtime profile in Content/Data/Crossings/Atmosphere.json drives them every tick."""
    for tag, pitch, yaw in (("MurimSun", -35, 158), ("MurimMoon", -30, -40)):
        sun = tag == "MurimSun"
        actor = spawn(ue.DirectionalLight, tag, (0, 0, 9000), 0, "Sky", (tag,))
        comp = actor.light_component
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        actor.set_actor_rotation(ue.Rotator(pitch=pitch, yaw=yaw), False)
        comp.set_intensity(9.4 if sun else 0.0)
        props(comp, atmosphere_sun_light=sun, atmosphere_sun_light_index=0 if sun else 1, cast_shadows=sun,
              cast_cloud_shadows=False, contact_shadow_length=.02, light_source_angle=.6 if sun else 1.8,
              enable_light_shaft_bloom=False, enable_light_shaft_occlusion=False, shadow_bias=.3, shadow_slope_bias=.4,
              dynamic_shadow_distance_movable_light=40000, dynamic_shadow_cascades=3)
    spawn(ue.SkyAtmosphere, "CitySky", folder="Sky")
    fill = spawn(ue.SkyLight, "CitySkyLight", (0, 0, 6000), folder="Sky").light_component
    fill.set_mobility(ue.ComponentMobility.MOVABLE)
    props(fill, real_time_capture=True, lower_hemisphere_is_black=True, sky_distance_threshold=60000.0,
          indirect_lighting_intensity=1.0, cast_shadows=True, cloud_ambient_occlusion=False,
          occlusion_max_distance=1600.0, contrast=.15, min_occlusion=.04)
    fill.set_intensity(1.0)
    sphere = load("/Engine/EngineSky/SM_SkySphere")
    for mode, radius in (("Visible", 4500000), ("SkyCapture", 4300000)):
        dome = spawn(ue.StaticMeshActor, "NightDome_" + mode, folder="Sky")
        comp = dome.static_mesh_component
        comp.set_static_mesh(sphere)
        comp.set_material(0, load(f"{LEGACY_LIGHTING}/MI_NightSkyDome_{mode}"))
        comp.set_collision_profile_name("NoCollision")
        scale = radius / sphere.get_bounds().box_extent.x
        dome.set_actor_scale3d(ue.Vector(scale, scale, scale))
        props(comp, cast_shadow=False, affect_distance_field_lighting=False, render_in_main_pass=mode == "Visible",
              visible_in_real_time_sky_captures=mode != "Visible")
    cloud = spawn(ue.VolumetricCloud, "CityClouds", folder="Sky").get_component_by_class(ue.VolumetricCloudComponent)
    props(cloud, material=clouds, layer_bottom_altitude=7.0, layer_height=0.7,
          view_sample_count_scale=1.0, reflection_view_sample_count_scale_value=.3)
    fog = spawn(ue.ExponentialHeightFog, "CityHaze", (0, 0, 0), folder="Sky", tags=("MurimHeightFog",)).component
    props(fog, fog_density=.006, fog_height_falloff=.03, start_distance=9000.0, enable_volumetric_fog=True,
          volumetric_fog_distance=20000.0)
    for name, e, s, radius in POCKETS:
        pocket = spawn(ue.LocalFogVolume, "Mist_" + name, plan_to_ue(e, s, .15), folder="Sky", tags=("MurimLocalFog",))
        scale = radius * 100 / 500.0  # The engine sphere has a 500 cm radius at scale 1.
        pocket.set_actor_scale3d(ue.Vector(scale, scale, scale))
        props(pocket.get_component_by_class(ue.LocalFogVolumeComponent), radial_fog_extinction=0.0,
              height_fog_extinction=0.0, height_fog_falloff=100.0 * radius / POCKET_SCALE_HEIGHT_M, fog_phase_g=.35)
    fill.recapture_sky()


def exposure():
    """Constant camera and grade settings. Exposure limits, toe and local contrast belong to the runtime profile."""
    post = spawn(ue.PostProcessVolume, "CityGrade", folder="Sky")
    settings = post.get_editor_property("settings")
    for key, value in dict(
            auto_exposure_method=ue.AutoExposureMethod.AEM_HISTOGRAM, auto_exposure_speed_up=3.0,
            auto_exposure_speed_down=1.2, auto_exposure_low_percent=10.0, auto_exposure_high_percent=90.0,
            indirect_lighting_intensity=1.0, lumen_diffuse_color_boost=1.0, lumen_skylight_leaking=0.0,
            lumen_scene_detail=1.0, lumen_scene_lighting_quality=1.0, lumen_final_gather_quality=1.0,
            local_exposure_detail_strength=1.0, bloom_threshold=-1.0, vignette_intensity=.12,
            motion_blur_amount=.25, motion_blur_max=2.0).items():
        settings.set_editor_property("override_" + key, True)
        settings.set_editor_property(key, value)
    props(post, unbound=True, enabled=True, settings=settings)


def water():
    path = MESHES + "/Engine/SM_CityWater"
    actor = spawn(ue.StaticMeshActor, "CityWater", folder="City", tags=("CityWater",))
    comp = actor.static_mesh_component
    comp.set_static_mesh(load(path))
    if exists(MATERIALS + "/MI_Water"):
        comp.set_material(0, load(MATERIALS + "/MI_Water"))
    comp.set_collision_profile_name("NoCollision")
    props(comp, cast_shadow=False, affect_distance_field_lighting=False)


def views():
    from views import HOME  # The same pose the runtime camera returns to.
    x, y, z, yaw, _ = HOME
    spawn(ue.PlayerStart, "CityStart", (x, y, z), yaw, "Cameras")


def weather_assets(rows):
    """The map and the in-place refresh must build the same weather systems."""
    particles.bank_runoff(rows, 2 * SECTOR_CM, MAX_EFFECT_SITES)
    return sky_material.build(), particles.build_all()


def main():
    for name, enabled in (("MurimCityAssemblyLibrary", hasattr(ue, "MurimCityAssemblyLibrary")),):
        if not enabled:
            raise RuntimeError(f"{name} is not compiled. Run engine/build_cpp.py first.")
    # Everything that can be wrong with the inputs is found before the old map is touched.
    data, problems = tables.read()
    stock, cover, lots, occupied = tables.manifest_rows(), page_rows("Cover"), page_rows("Lots"), tables.occupied_lots()
    load_city()
    if len(data["mesh"]) < MIN_PLACEMENTS or not cover or len(lots) != 213:
        raise RuntimeError(f"Refusing to assemble: {len(data['mesh'])} placements, {len(cover)} cover rows, {len(lots)} lots")
    for line in tables.summary(problems):
        ue.log_warning("[SJX] TABLE " + line)
    used = {(r["group"], r["mesh"]) for r in data["mesh"]} | {
        (stock[n]["group"], n) for n in [r["leaf"] for r in data["doors"]] + [r["mesh"] for r in data["berths"]]}
    absent = sorted(name for group, name in used if not exists(f"{MESHES}/{group}/{name}"))
    if problems or absent:
        raise RuntimeError(f"Refusing to assemble: {len(problems)} table faults, {len(absent)} meshes not imported {absent[:12]}")
    clouds, systems = weather_assets(data["effects"])
    fresh_map()
    sky(clouds)
    exposure()
    water()
    views()
    weather(systems)
    missing = Counter()
    missing += meshes(data["mesh"], stock, occupied)
    missing += doors(data["doors"], stock)
    missing += berths(data["berths"], stock)
    shelter(cover, lots)
    lights(data["lights"])
    paper_lets_light_through()
    effects(data["effects"], systems)
    ue.SystemLibrary.execute_console_command(world(), "Editor.AsyncAssetCompilationFinishAll")
    ue.MurimCityAssemblyLibrary.set_current_level_to_persistent(world())
    if not ue.MurimCityAssemblyLibrary.save_streaming_sublevels(world()):
        raise RuntimeError("Sublevel save failed")
    if not ue.get_editor_subsystem(ue.LevelEditorSubsystem).save_current_level():
        raise RuntimeError("Map save failed")
    retired = retired_meshes(stock)
    for path in retired:  # Only now, because the map saved before this one still used them.
        ue.EditorAssetLibrary.delete_asset(path)
    if retired:
        log(f"removed {len(retired)} meshes without a manifest row: {', '.join(p.rpartition('/')[2] for p in retired[:20])}")
    particles.cleanup_retired()
    for name, count in missing.most_common(60):
        ue.log_warning(f"[SJX] NOT IMPORTED {name} x{count}")
    log(f"saved {MAP} with {len(actors())} actors")
