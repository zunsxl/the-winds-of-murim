"""Render the "after" view of a settled design from every review camera, before anyone builds it.

Existing buildings and objects use their real meshes. New objects appear as plain stand-ins of the right
size, and changed ground is shown as a smooth bank. Each view records which named things are actually
visible, so a blocked or misaimed camera is caught while it is still a line in a file.

python -B tools/city/render_design.py --plan docs/specs/vX.Y.Z-district.json --out docs/reviews/<proposal>/images/after
"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/city"), str(ROOT / "tools/dcc")]
import district_design as design_rules
from dcc_env import load_env_local
import object_library
import shuangjin_common as sj

SCENE = r'''
import json, math, os, sys
import bpy
from mathutils import Vector
cfg = json.load(open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8"))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = cfg["samples"]
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.render.resolution_x, scene.render.resolution_y = cfg["size"]
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 82
scene.render.use_persistent_data = True
scene.view_settings.view_transform = "AgX"
world = bpy.data.worlds.new("Sky"); scene.world = world; world.use_nodes = True
back = world.node_tree.nodes["Background"]
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
scene.collection.objects.link(sun)
sun.rotation_euler = (math.radians(46), math.radians(18), math.radians(-38))
COLOURS = (("leaf foliage grass canopy frond bamboo turf flower shrub needle", (.20,.30,.13)), ("bark trunk", (.22,.17,.12)), ("rock boulder cliff scree", (.36,.35,.33)), ("roof tile", (.17,.20,.24)), ("plaster wall", (.74,.70,.62)), ("timber wood lattice shutter joinery", (.27,.16,.10)),
  ("stone masonry flag plinth contact", (.45,.44,.41)), ("fabric cloth banner bazaar textile", (.24,.32,.46)),
  ("emissive window glow", (.95,.76,.42)), ("trade prop", (.52,.38,.24)), ("dressing", (.60,.50,.36)), ("letter", (.80,.72,.55)),
  ("household", (.50,.58,.54)), ("ground", (.40,.41,.33)), ("water", (.20,.34,.38)), ("new", (.80,.43,.22)), ("newcloth", (.78,.60,.40)))
mats = {}
def material(name):
    key = (name or "x").lower()
    if key not in mats:
        hit = [c for words, c in COLOURS if any(w in key for w in words.split())]
        if key.startswith("new"): hit = [(.80,.43,.22)]
        m = bpy.data.materials.new(key); m.use_nodes = True
        n = m.node_tree.nodes["Principled BSDF"]
        n.inputs["Base Color"].default_value = (*(hit[0] if hit else (.52,.48,.42)), 1)
        n.inputs["Roughness"].default_value = .75
        mats[key] = m
    return mats[key]
meshes = {}
def imported(path):
    if path not in meshes:
        stat = os.stat(path)
        kept = os.path.join(cfg["cache"], f"{os.path.basename(path)[:-4]}-{stat.st_size}-{int(stat.st_mtime)}.blend")
        if os.path.isfile(kept):
            with bpy.data.libraries.load(kept) as (src, dst): dst.meshes = list(src.meshes)
            meshes[path] = list(dst.meshes)
            for data in meshes[path]:
                for i, m in enumerate(data.materials): data.materials[i] = material(m.name.split(".")[0] if m else "")
            return meshes[path]
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=path, use_custom_normals=True)
        keep = []
        for o in [o for o in bpy.data.objects if o not in old]:
            if o.type == "MESH" and not o.name.startswith(("UBX_", "UCX_", "UCP_", "USP_")):
                for i, m in enumerate(o.data.materials): o.data.materials[i] = material(m.name if m else "")
                if not o.data.materials: o.data.materials.append(material(""))
                keep.append(o.data)
            bpy.data.objects.remove(o, do_unlink=True)
        meshes[path] = keep
        if keep:
            part = f"{kept}.{os.getpid()}.part"
            bpy.data.libraries.write(part, set(keep), compress=False)
            try: os.replace(part, kept)
            except OSError:
                # Another job saved the same mesh first and may be reading it.
                if not os.path.isfile(kept): raise
                os.remove(part)
    return meshes[path]
def put(data, row):
    o = bpy.data.objects.new(row["id"], data)
    o["owner"] = row["owner"]
    o.location = [v * .01 for v in row["at"]]
    o.rotation_euler = (0, 0, math.radians(row["yaw"]))
    o.scale = (.01, .01, .01)
    scene.collection.objects.link(o)
def block(size, kind):
    """Readable stand-in: racks, tubs and benches rather than a bare cube."""
    w, d, h = size
    v, f = [], []
    def add(x0, y0, z0, x1, y1, z1):
        n = len(v)
        v.extend([(x, y, z) for z in (z0, z1) for x, y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))])
        f.extend([[n+i for i in q] for q in ((3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))])
    if kind == "flat" or h < 6: add(-w/2,-d/2,0,w/2,d/2,h)
    elif kind == "hang":
        add(-w/2,-4,h-6,w/2,4,h)
        n = max(3, int(w//28))
        for i in range(n):
            x = -w/2 + (i+.5)*w/n
            add(x-.3*w/n,-d*.35,h*(.12+.16*(i%3)),x+.3*w/n,d*.35,h-6)
    elif kind == "wall":
        add(-w/2,d/2-4,0,w/2,d/2,h)
        n = max(3, int(w//24))
        for i in range(n):
            x = -w/2 + (i+.5)*w/n
            add(x-.32*w/n,-d/2,h*(.12+.2*(i%2)),x+.32*w/n,d/2-4,h*(.5+.12*(i%3)))
    else:
        deck = min(h*.62, 82)
        add(-w/2,-d/2,deck-7,w/2,d/2,deck)
        for x in (-1,1):
            for y in (-1,1): add(x*(w/2-4)-4,y*(d/2-4)-4,0,x*(w/2-4)+4,y*(d/2-4)+4,deck)
        add(-w*.42,-d*.36,8,w*.42,d*.36,deck*.55)
        if h > deck + 12:
            for x in (-1,1): add(x*(w/2-3)-3,d/2-7,deck,x*(w/2-3)+3,d/2-1,h)
            add(-w/2,d/2-8,h-7,w/2,d/2,h)
            n = max(3, int(w//30))
            for i in range(n):
                x = -w/2 + (i+.5)*w/n
                add(x-.3*w/n,-d*.18,deck,x+.3*w/n,d*.3,deck+(h-deck)*(.35+.17*(i%3)))
    m = bpy.data.meshes.new("standin"); m.from_pydata(v, [], f); m.materials.append(material("new")); m.update()
    return m
for row in cfg["rows"]:
    if "fbx" in row:
        for data in imported(row["fbx"]): put(data, row)
    else: put(block(row["size"], row["kind"]), row)
g = cfg["ground"]
n, step = g["n"], g["step"]
verts = [(g["x"]+i*step, g["y"]+j*step, g["z"][j*n+i]) for j in range(g["rows"]) for i in range(n)]
faces = [(j*n+i, j*n+i+1, (j+1)*n+i+1, (j+1)*n+i) for j in range(g["rows"]-1) for i in range(n-1)]
m = bpy.data.meshes.new("ground"); m.from_pydata(verts, [], faces); m.materials.append(material("ground")); m.update()
for p in m.polygons: p.use_smooth = True
put(m, dict(id="ground", owner="ground", at=(0,0,0), yaw=0))
s = 60000; w = bpy.data.meshes.new("water"); w.from_pydata([(-s,-s,0),(s,-s,0),(s,s,0),(-s,s,0)], [], [(0,1,2,3)]); w.materials.append(material("water"))
put(w, dict(id="water", owner="water", at=(0,0,cfg["water"]), yaw=0))
data = bpy.data.cameras.new("Eye"); data.clip_start = .05; data.clip_end = 3000
cam = bpy.data.objects.new("Eye", data); scene.collection.objects.link(cam); scene.camera = cam
data.lens_unit = "FOV"
lamp = bpy.data.objects.new("Lamp", bpy.data.lights.new("Lamp", "POINT")); lamp.data.shadow_soft_size = .3
scene.collection.objects.link(lamp)
bpy.context.view_layer.update()
report = {}
deps = bpy.context.evaluated_depsgraph_get()
seats = {}
for q in cfg.get("seats", []):
    top, hit = Vector([q["at"][0]*.01, q["at"][1]*.01, q["at"][2]*.01 + 2.2]), False
    for _ in range(12):
        hit, where, _, _, obj, _ = scene.ray_cast(deps, top, Vector((0, 0, -1)))
        if not hit or obj.get("owner") in ("street", "ground"): break
        top = where - Vector((0, 0, .002))
    seats.setdefault(q["key"], []).append(round(where.z*100, 1) if hit else None)
for c in cfg["cameras"]:
    data.angle = math.radians(c.get("fov", 75))
    cam.location = [v*.01 for v in c["eye"]]
    yaw, pitch = math.radians(c["yaw"]), math.radians(c["pitch"])
    look = Vector((math.cos(yaw)*math.cos(pitch), math.sin(yaw)*math.cos(pitch), math.sin(pitch)))
    cam.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()
    night = c.get("light") == "night"
    sun.data.energy = .06 if night else 3.4
    sun.data.color = (.6,.72,1) if night else (1,.95,.86)
    back.inputs[0].default_value = (.05,.08,.16,1) if night else (.58,.72,.90,1)
    back.inputs[1].default_value = .5 if night else 1.1
    inside = c.get("lamp")
    lamp.data.energy = 90 if inside else (160 if night else 0)
    lamp.data.color = (1,.72,.42)
    lamp.location = [v*.01 for v in (inside or [c["eye"][0]+500*look.x, c["eye"][1]+500*look.y, c["eye"][2]+110])]
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    seen, near, total = {}, 0, 0
    quat = cam.rotation_euler.to_quaternion(); half = math.tan(data.angle/2)
    for j in range(45):
        for i in range(80):
            ray = quat @ Vector((half*((i+.5)/40-1), half*9/16*(1-(j+.5)/22.5), -1)).normalized()
            hit, where, _, _, obj, _ = scene.ray_cast(deps, cam.location, ray)
            total += 1
            if hit:
                seen[obj.get("owner","")] = seen.get(obj.get("owner",""), 0) + 1
                near += (where-cam.location).length < .45
    report[c["id"]] = dict(seen={k: v/total for k, v in seen.items()}, near=near/total)
    if cfg["render"]:
        scene.render.filepath = os.path.join(cfg["out"], c["id"] + ".jpg")
        bpy.ops.render.render(write_still=True)
    print("VIEW", c["id"], flush=True)
json.dump(dict(views=report, seats=seats), open(cfg["report"], "w", encoding="utf-8"))
'''


def ground(root, bounds, design, lots, step=100):
    """Sampled terrain with each new pad and repair area eased to its planned height."""
    height = _height_reader(root)
    x0, y0, x1, y1 = (100 * round(v / 100) for v in bounds)
    n, rows = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
    level = []
    for key, foot in design.get("footings", {}).items():
        item = design["newLots"].get(key) or design["places"][key]
        level.append((item["centerCm"], item["yawDeg"], [v / 2 + 70 for v in foot["padCm"]]))
    pads = []
    pads += [(r["centerCm"], 560) for r in lots]
    z = []
    for j in range(rows):
        for i in range(n):
            x, y = x0 + i * step, y0 + j * step
            h = height(x, y)
            for center, reach in pads:
                away = math.dist((x, y), center[:2])
                if away < reach * 1.7:
                    blend = min(1.0, max(0.0, (reach * 1.7 - away) / (reach * 0.7)))
                    h = h * (1 - blend) + min(h, center[2] - 12) * blend if h > center[2] - 12 else h
            for center, yaw, half in level:
                if math.dist((x, y), center[:2]) > 1500:
                    continue
                u, v = design_rules.turn(x - center[0], y - center[1], -yaw)
                out = math.hypot(max(0, abs(u) - half[0]), max(0, abs(v) - half[1]))
                if out < 260:
                    h += (center[2] - 6 - h) * (1 - out / 260)
            z.append(round(h, 1))
    return dict(x=x0, y=y0, n=n, rows=rows, step=step, z=z)


def _height_reader(root):
    import numpy as np
    from PIL import Image

    raw = (np.asarray(Image.open(root / "Staging/Terrain/T_Shuangjin_H16.png"), dtype=np.float64) - 32768.0) / 1.28

    def height(x, y):
        i = min(raw.shape[1] - 1, max(0, round(x / 100 + 504)))
        j = min(raw.shape[0] - 1, max(0, round(y / 100 + 504)))
        return float(raw[j, i])

    return height


def collect(design, plan, root=ROOT):
    """Everything that should stand in the finished district."""
    root = Path(root)
    layout, catalog = sj.load_layout(root), sj.load_catalog(root)
    spaces, lots = design_rules.spaces_for(design, layout)
    sizes = dict(object_library.load(root), **design["newObjects"])
    area = plan["area"]
    rows = []

    def add(key, owner, variant, at, yaw, inside=False):
        if variant in catalog:
            path = root / catalog[variant]["mesh"]
            if path.is_file():
                rows.append(dict(id=key, owner=owner, fbx=str(path.resolve()), at=list(at), yaw=yaw, inside=inside))
        else:
            new = sizes[variant]
            at = list(at)
            if new["mount"] == "hang":
                at[2] -= new["sizeCm"][2]
            rows.append(dict(id=key, owner=owner, size=new["sizeCm"], kind=new["mount"], at=at, yaw=yaw, inside=inside))

    street = f"SM_Street_{area}_Connections"
    path = root / f"Staging/Meshes/Shuangjin/Streets/{street}.fbx"
    if path.is_file():
        rows.append(dict(id=street, owner="street", fbx=str(path.resolve()), at=[0, 0, 0], yaw=0))
    replaced = set(design["rooms"])
    gone = set(design["places"]) | set(design.get("removed", []))
    for r in sj.read_table(root / f"Staging/City/Placement_{area}.json"):
        if r["spaceId"] in replaced and r["layer"] != "Door" or r["layer"] == "Door" and r["spaceId"] == "":
            if r["layer"] == "Door" and f"{r['ownerId']}_Sp_01" not in replaced:
                add(r["id"], r["ownerId"], r["variant"], r["locationCm"], r["yawDeg"])
            continue
        owner = r["ownerId"]
        if owner in gone or any(r["id"].startswith(g + "_") or r["id"] == g for g in gone):
            continue
        add(r["id"], owner, r["variant"], r["locationCm"], r["yawDeg"], bool(r["spaceId"]))
    for key, new in design["newLots"].items():
        add(key, key, new["design"], new["centerCm"], new["yawDeg"])
        if new["apertureKind"] == "OpenStorefront":
            x, y = design_rules.turn(*catalog[new["design"]]["sockets"]["Door_01"][:2], new["yawDeg"])
            add(key + "_Front", key, "SM_Storefront_ArcadeBay_01",
                (new["centerCm"][0] + x, new["centerCm"][1] + y, new["centerCm"][2]), new["yawDeg"])
    for key, place in design["places"].items():
        if "design" in place:
            add(key, key, place["design"], place["centerCm"], place["yawDeg"])
        for n, it in enumerate(place.get("items") or []):
            x, y = design_rules.turn(it["at"][0], it["at"][1], place["yawDeg"])
            add(f"{key}_{n}", key, it["object"], (place["centerCm"][0] + x, place["centerCm"][1] + y,
                place["centerCm"][2] + (it["at"][2] if len(it["at"]) > 2 else 0)), place["yawDeg"] + it.get("yaw", 0))
    for key, room in design["rooms"].items():
        lot = lots[spaces[key]["buildingId"]]
        placed, order = design_rules.place_items(room, sizes)
        for name in order:
            p = placed[name]
            x, y = design_rules.turn(p["x"], p["y"], lot["yawDeg"])
            z = p["box"][2] if p["mount"] != "hang" else p["box"][5]
            add(f"{key}_{name}", key, p["object"], (lot["centerCm"][0] + x, lot["centerCm"][1] + y, lot["centerCm"][2] + z),
                lot["yawDeg"] + p["yaw"], True)
        sign = room["sign"]
        half_w, half_d = lot["footprintCm"][2]
        inner = 210 if spaces[key]["hasOpenFrontCounter"] else 165
        bay = -(inner + (half_w - 17 - inner) / 2)
        out = -half_d - (26 if sign["mount"] == "beside door" else 26 + sizes[sign["object"]]["sizeCm"][0] / 2)
        x, y = design_rules.turn(bay, out, lot["yawDeg"])
        add(key + "_Sign", key + "_Sign", sign["object"], (lot["centerCm"][0] + x, lot["centerCm"][1] + y, lot["centerCm"][2] + 326),
            lot["yawDeg"] + (90 if sign["mount"] == "projecting" else 0))
    return rows, spaces, lots


PLANTS = ("Tree_", "Bamboo_", "Groundcover_Shrub", "Groundcover_Grass", "Groundcover_Wildflower", "Rock_")


def planting(design, root, source):
    """The city's existing plants and rocks, plus those this design adds."""
    rows, folders = [], dict(Rock="Rocks")
    try:
        old = sj.read_table(source)
    except (OSError, KeyError, ValueError) as exc:
        print(f"Existing plants not shown ({source.name}: {exc}). Pass --planting with the last city assembly.")
        old = []
    # The city assembly replants around whatever the layout holds, so show old plants only where they can stay.
    layout, catalog = sj.load_layout(root), sj.load_catalog(root)
    taken = [s[1:] for s in structure_corners(design, layout, catalog).values()]
    pieces = [p["centerCm"] for p in design["places"].values() if p.get("items")]
    points = []
    for r in old:
        family, (x, y) = r["family"], r["point"][:2]
        if not family.startswith(PLANTS):
            continue
        room = design_rules.plant_room(family) if family in design_rules.PLANT_CM else 150
        if any(design_rules.plant_hits(x, y, room, poly) for poly in taken) or any(math.dist((x, y), p[:2]) < room + 200 for p in pieces):
            continue
        points.append((r["id"], "plants", family, r["point"]))
    groups = design.get("planting", {})
    height = _height_reader(root) if groups else None
    for key, group in groups.items():
        for n, (family, x, y, yaw) in enumerate(group["points"]):
            points.append((f"{key}_{n}", key, family, (x, y, height(x, y), yaw)))
    for key, owner, family, (x, y, z, yaw) in points:
        path = root / f"Staging/Meshes/{folders.get(family.split('_')[0], 'Foliage')}/SM_{family}.fbx"
        if path.is_file():
            rows.append(dict(id=key, owner=owner, fbx=str(path.resolve()), at=[x, y, z], yaw=yaw, inside=False))
    return rows


def structure_corners(design, layout, catalog):
    """Centre and corners of every new building and structure, for measuring the untouched ground."""
    feet = {r["design"]: r["footprintCm"] for r in layout["Lots"] if r["kind"] == "Modular"}
    out = {}
    for key, new in design["newLots"].items():
        c = new["centerCm"]
        out[key] = [c[:2], *([c[i] + v for i, v in enumerate(design_rules.turn(*p, new["yawDeg"]))] for p in feet[new["design"]])]
    for key, place in design["places"].items():
        if "design" in place:
            out[key] = [place["centerCm"][:2], *design_rules.corners(place["centerCm"], place["yawDeg"], catalog[place["design"]]["spanCm"])]
    return out


def cameras(design, plan, spaces, lots):
    out = []
    for c in plan["referenceViews"]:
        out.append(dict(id=c["id"], eye=c["eyeCm"], yaw=c["yawDeg"], pitch=c.get("pitchDeg", -4), must=c.get("mustShow", [])))
    for w in plan.get("environmentalWitnesses", []):
        light = "night" if "Night" in w["id"] else "day"
        out.append(dict(id=w["id"], eye=w["eyeCm"], yaw=w["yawDeg"], pitch=w.get("pitchDeg", -5), light=light, must=w.get("mustShow", [])))
    for zone, s in plan["studies"].items():
        yaw, pitch = math.radians(s["yawDeg"]), math.radians(s["pitchDeg"])
        back = (math.cos(yaw) * math.cos(pitch), math.sin(yaw) * math.cos(pitch), math.sin(pitch))
        out.append(dict(id="study_" + zone, eye=[s["targetCm"][i] - 200 * back[i] for i in range(3)], yaw=s["yawDeg"],
                        pitch=s["pitchDeg"], fov=60, must=s.get("mustShow", [])))
    for key in design["rooms"]:
        lot, space = lots[spaces[key]["buildingId"]], spaces[key]
        front = space["clearBoxCm"][1] - 90
        x, y = design_rules.turn(0, front, lot["yawDeg"])
        lx, ly = design_rules.turn(60, 40, lot["yawDeg"])
        base = lot["centerCm"]
        out.append(dict(id="door_" + key, eye=[base[0] + x, base[1] + y, base[2] + design_rules.EYE], yaw=lot["yawDeg"] + 90,
                        pitch=-9, must=[key], lamp=[base[0] + lx, base[1] + ly, base[2] + 290]))
    return out


INDOOR = 3500


def reach(view):
    """How far away something can still matter to a view. Shop doorways need only their neighbours."""
    return INDOOR if view["id"].startswith("door_") else 16000


def matters(row, view):
    if row["owner"] == "street" or row["owner"] in view["must"]:
        return True
    if row["owner"] == "plants" or row["owner"].startswith("PLANT_"):
        return math.dist(row["at"][:2], view["eye"][:2]) < min(reach(view), 9000)
    return math.dist(row["at"][:2], view["eye"][:2]) < (INDOOR if row.get("inside") else reach(view))


def view_key(view, rows, base):
    """Fingerprint of everything that can change one image."""
    near = [dict(r, fbx=[Path(r["fbx"]).name, Path(r["fbx"]).stat().st_size, int(Path(r["fbx"]).stat().st_mtime)]) if "fbx" in r else r
            for r in rows if matters(r, view)]
    parts = [view, near, base["ground"], base["water"], base["size"], base["samples"], SCENE]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def run_jobs(args, blender, base, views, rows, work, seats=()):
    """Split the views between Blender processes, each loading only what stands near its own cameras."""
    doors = sorted((v for v in views if reach(v) == INDOOR), key=lambda v: v["eye"][0])
    wide = sorted((v for v in views if reach(v) != INDOOR), key=lambda v: v["eye"][0])
    count = max(1, min(args.jobs, len(views)))
    # Doorway and street views never share a job: a street view would drag the whole district in.
    door_jobs = 0 if not doors else count if not wide else max(1, min(count - 1, round(count * len(doors) / (len(doors) + 1.5 * len(wide)))))
    wide_jobs = 0 if not wide else max(1, count - door_jobs)
    groups = [part[len(part) * i // jobs:len(part) * (i + 1) // jobs] for part, jobs in ((doors, door_jobs), (wide, wide_jobs)) for i in range(jobs)]
    groups = [g for g in groups if g] + [s for s in seats if s["seats"]]
    running = []
    for n, group in enumerate(groups):
        probe = group if isinstance(group, dict) else None
        near = [r for r in rows if (r["owner"] == "street" if probe else any(matters(r, v) for v in group))]
        folder = work / f"job{n}"
        folder.mkdir(parents=True, exist_ok=True)
        report = folder / "report.json"
        report.unlink(missing_ok=True)
        cfg = dict(base, **(probe or {}), rows=near, cameras=[] if probe else group, report=str(report.resolve()))
        (folder / "job.json").write_text(json.dumps(cfg), encoding="utf-8")
        log = open(folder / "blender.log", "w", encoding="utf-8", errors="replace")
        running.append((subprocess.Popen([str(blender), "--background", "--factory-startup", "--python-exit-code", "1", "-t", str(args.threads),
                                          "--python", str(work / "scene.py"), "--", str(folder / "job.json")], stdout=log, stderr=log), report, log))
    result, failed = dict(views={}, seats={}), []
    for process, report, log in running:
        code = process.wait()
        log.close()
        if code or not report.is_file():
            failed.append(Path(log.name).read_text(encoding="utf-8", errors="replace")[-1200:])
        else:
            for part, found in json.loads(report.read_text(encoding="utf-8")).items():
                result[part].update(found)
    if failed:
        raise SystemExit("\n".join(failed))
    return result


def find_blender(root):
    named = [os.environ.get("BLENDER_BIN"), load_env_local(root).get("BLENDER_BIN"), shutil.which("blender")]
    named += [f"C:/Program Files/Blender Foundation/Blender {v}/blender.exe" for v in ("5.2", "5.1", "5.0", "4.5")]
    return next((Path(p) for p in named if p and Path(p).is_file()), None)


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--plan", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True, help="folder for the after images")
    cli.add_argument("--root", type=Path, default=ROOT, help="checkout holding the real meshes")
    cli.add_argument("--only", default="", help="comma-separated camera IDs, or a prefix ending in *")
    cli.add_argument("--measure", action="store_true", help="check what each camera sees without rendering")
    cli.add_argument("--planting", type=Path, help="Sites.json from the last city assembly, to show existing plants")
    cli.add_argument("--fresh", action="store_true", help="redraw views even if nothing near them changed")
    cli.add_argument("--samples", type=int, default=12)
    cli.add_argument("--jobs", type=int, default=3, help="Blender processes to run side by side")
    cli.add_argument("--threads", type=int, default=4, help="threads for each process")
    args = cli.parse_args()
    plan = design_rules.load(args.plan)
    source = args.plan.with_name(plan["design"])
    design = design_rules.load(source)
    rows, spaces, lots = collect(design, plan, args.root)
    rows += planting(design, args.root, args.planting or args.root / "Saved/SJ022/Sites.json")
    views = cameras(design, plan, spaces, lots)
    picks = [p.strip() for p in args.only.split(",") if p.strip()]
    if picks:
        views = [v for v in views if any(v["id"].startswith(p[:-1]) if p.endswith("*") else v["id"] == p for p in picks)]
    xs, ys = [r["at"][0] for r in rows if r["owner"] != "street"], [r["at"][1] for r in rows if r["owner"] != "street"]
    bounds = (min(xs) - 5000, min(ys) - 5000, max(xs) + 5000, max(ys) + 5000)
    work = args.root / "Saved/Previews/design-render"
    work.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    near_lots = [l for k, l in lots.items() if bounds[0] < l["centerCm"][0] < bounds[2] and bounds[1] < l["centerCm"][1] < bounds[3]]
    cache = work / "meshes"
    cache.mkdir(exist_ok=True)
    base = dict(ground=ground(args.root, bounds, design, near_lots), water=20, size=[960, 540], samples=args.samples,
                render=not args.measure, out=str(work.resolve()), cache=str(cache.resolve()))
    (work / "scene.py").write_text(SCENE, encoding="utf-8")
    blender = find_blender(args.root)
    if blender is None:
        cli.exit(1, "Blender not found. Set BLENDER_BIN in .env.local\n")
    seats = []
    for key, place in design["places"].items():
        for it in place.get("items") or []:
            if design_rules.grounded(it):
                x, y = design_rules.turn(it["at"][0], it["at"][1], place["yawDeg"])
                seats.append(dict(key=key, at=[place["centerCm"][0] + x, place["centerCm"][1] + y, place["centerCm"][2]]))
    shown = design.get("previews") or {}
    keys = {v["id"]: view_key(v, rows, base) for v in views}
    kept = {}
    for v in views:
        old = (shown.get("views") or {}).get(v["id"]) or {}
        image = args.out / (v["id"] + ".jpg")
        if (not args.measure and not args.fresh and old.get("inputs") == keys[v["id"]] and image.is_file()
                and hashlib.sha256(image.read_bytes()).hexdigest() == old.get("sha256")):
            kept[v["id"]] = old
    views = [v for v in views if v["id"] not in kept]
    if kept:
        print(f"{len(kept)} views unchanged, {len(views)} to draw")
    shapes = structure_corners(design, sj.load_layout(args.root), sj.load_catalog(args.root))
    probes = [dict(key=k, at=[x, y, (design["newLots"].get(k) or design["places"][k])["centerCm"][2] + 700]) for k, ps in shapes.items() for x, y in ps]
    untouched = dict(design, newLots={}, footings={})
    jobs = [dict(seats=seats), dict(seats=probes, ground=ground(args.root, bounds, untouched, []))]
    found = run_jobs(args, blender, base, views, rows, work, jobs)
    report = found["views"]
    for key, z in found["seats"].items():
        if key in shapes:
            planned = (design.get("footings", {}).get(key) or {}).get("groundCm") or []
            if len(planned) != len(z) or any(v is None or abs(a - v) > 15 for a, v in zip(planned, z)):
                print(f"FOOTING {key}: recorded {planned}, ground {z}")
            continue
        real = [v for v in z if v is not None]
        place = design["places"][key]
        want = [place["centerCm"][2] + (i["at"][2] if len(i["at"]) > 2 else 0) for i in place["items"] if design_rules.grounded(i)]
        if len(real) < len(z) or max(real) - min(real) > design_rules.SEAT_SPREAD or any(abs(a - b) > 5 for a, b in zip(want, z)):
            print(f"SEAT {key}: planned {want}, ground {z}")
    # A partial run may keep other views only while the design they were drawn from still stands.
    old = shown.get("views", {}) if picks and shown.get("designSha256") == design_rules.digest(design) else {}
    old = dict(old, **kept)
    for v in views:
        got = report[v["id"]]
        shows = {k: round(sum(s for o, s in got["seen"].items() if o == k or o.startswith(k + "_")), 4) for k in v["must"]}
        weak = [k for k, s in shows.items() if s < 0.002]
        print(f"{'WEAK ' if weak or got['near'] > 0.2 else 'ok   '}{v['id']:34} near {got['near']:.0%}  " +
              " ".join(f"{k}={s:.1%}" for k, s in shows.items()))
        if args.measure:
            continue
        final = args.out / (v["id"] + ".jpg")
        shutil.copyfile(work / (v["id"] + ".jpg"), final)
        old[v["id"]] = dict(image=Path(os.path.relpath(final.resolve(), source.resolve().parent)).as_posix(),
                            sha256=hashlib.sha256(final.read_bytes()).hexdigest(), inputs=keys[v["id"]], shows=shows, lensBlocked=got["near"] > 0.2)
    if not args.measure:
        design["previews"] = dict(designSha256=design_rules.digest(design), seats=found["seats"], views=old)
        source.write_text(json.dumps(design, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print("Recorded", len(old), "after-previews in", source.name)


if __name__ == "__main__":
    main()
