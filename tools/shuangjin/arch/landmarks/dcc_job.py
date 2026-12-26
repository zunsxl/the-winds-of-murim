"""Runs inside Blender through dcc.py: export the cached landmark meshes, or render their review views.

  ... dcc_job.py export [names] [--only=SM_Name,SM_Other]
  ... dcc_job.py culls [names]       rays from every room and from outside: lists back faces a player would see through
  ... dcc_job.py review [name[:view,view]] ... [--night] [--size=960x540]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from tools.shuangjin.arch.landmarks.build import CACHE, NAMES  # noqa: E402
from tools.shuangjin.common import cache_data, frame, preview  # noqa: E402
from tools.shuangjin.common.meshkit import write_manifest  # noqa: E402
try:
    from tools.shuangjin.surface.slots import SLOTS  # noqa: E402
except ImportError:
    SLOTS = {}

args = sys.argv[sys.argv.index("--") + 1:]
mode, rest = args[0], [a for a in args[1:] if not a.startswith("--")]
opts = dict((a[2:].split("=") + ["1"])[:2] for a in args if a.startswith("--"))


def load(name):
    with open(CACHE / f"{name}.sjc", "rb") as fh:
        return cache_data.load(fh)


def gpu(scene):
    try:
        pref = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            pref.compute_device_type = kind
            pref.get_devices()
            dev = [d for d in pref.devices if d.type == kind]
            if dev:
                for d in pref.devices:
                    d.use = d.type == kind
                scene.cycles.device = "GPU"
                return
    except Exception as err:   # review only, the CPU path always works
        print("GPU unavailable", err)
    scene.cycles.device = "CPU"


def dress(mat):
    """Approximate the in-engine surface: staged textures at their real tile size, grime, wear, moss and lost plaster from vertex colour."""
    nt = mat.node_tree
    if not nt or nt.nodes.get("Tint"):
        return
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return
    info, new, link = SLOTS.get(mat.name), nt.nodes.new, nt.links.new

    def image(slot, kind, size, colour):
        path = frame.STAGE / "Textures" / f"T_{slot}_{kind}.png"
        if not path.is_file():
            return None
        uv = new("ShaderNodeUVMap")
        uv.uv_map = "UV0"
        mp = new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1 / size[0], 1 / size[1], 1)
        link(uv.outputs[0], mp.inputs[0])
        tx = new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(str(path), check_existing=True)
        tx.image.alpha_mode = "CHANNEL_PACKED"      # alpha is height, not coverage
        tx.image.colorspace_settings.name = "sRGB" if colour else "Non-Color"
        link(mp.outputs[0], tx.inputs[0])
        return tx

    def maths(op, a, b):
        n = new("ShaderNodeMath")
        n.operation = op
        for k, v in enumerate((a, b)):
            if hasattr(v, "is_linked"):
                link(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n.outputs[0]

    def mix(a, b, f, mode="MIX"):
        n = new("ShaderNodeMix")
        n.data_type, n.blend_type = "RGBA", mode
        for v, k in ((a, 6), (b, 7), (f, 0)):
            if hasattr(v, "is_linked"):
                link(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v if k == 0 else (*v, 1)
        return n.outputs[2]

    vc = new("ShaderNodeVertexColor")
    vc.layer_name, vc.name = "Col", "Tint"
    sep = new("ShaderNodeSeparateColor")
    link(vc.outputs[0], sep.inputs[0])
    R, G, B = sep.outputs[0], sep.outputs[1], sep.outputs[2]
    size = info["size"] if info else (1, 1)
    d = image(mat.name, "D", size, True)
    base = d.outputs[0] if d else tuple(bsdf.inputs["Base Color"].default_value)[:3]
    plaster = mat.name.startswith("Plaster")
    if plaster and d:
        core = image("Brick_Grey", "D", SLOTS["Brick_Grey"]["size"], True)
        mask = new("ShaderNodeMapRange")
        link(maths("SUBTRACT", maths("ADD", G, 0.0), maths("MULTIPLY", d.outputs[1], .55)), mask.inputs[0])
        mask.inputs[1].default_value, mask.inputs[2].default_value = -.08, .0
        base = mix(base, core.outputs[0], mask.outputs[0])
    elif info:
        base = mix(base, info["wear"], maths("MULTIPLY", G, .8), "MULTIPLY")
    base = mix(base, info["grime"] if info else (.4, .36, .3), maths("MULTIPLY", R, .85), "MULTIPLY")
    if not mat.name.startswith(("Cloth", "Rope", "Straw", "Paper")):
        base = mix(base, (.045, .06, .022), maths("MULTIPLY", B, .75))
    link(base, bsdf.inputs["Base Color"])
    nrm = image(mat.name, "N", size, False)
    if nrm:
        sp = new("ShaderNodeSeparateColor")
        link(nrm.outputs[0], sp.inputs[0])
        cb = new("ShaderNodeCombineColor")
        link(sp.outputs[0], cb.inputs[0]), link(maths("SUBTRACT", 1.0, sp.outputs[1]), cb.inputs[1]), link(sp.outputs[2], cb.inputs[2])
        nm = new("ShaderNodeNormalMap")
        link(cb.outputs[0], nm.inputs["Color"])
        link(nm.outputs[0], bsdf.inputs["Normal"])
    orm = image(mat.name, "ORM", size, False)
    if orm:
        sp = new("ShaderNodeSeparateColor")
        link(orm.outputs[0], sp.inputs[0])
        link(sp.outputs[1], bsdf.inputs["Roughness"])
        if mat.name in ("Iron", "Bronze"):
            link(sp.outputs[2], bsdf.inputs["Metallic"])
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")     # Unreal culls back faces, so the preview does too
    geo, clear, cull = new("ShaderNodeNewGeometry"), new("ShaderNodeBsdfTransparent"), new("ShaderNodeMixShader")
    link(geo.outputs["Backfacing"], cull.inputs[0]), link(bsdf.outputs[0], cull.inputs[1]), link(clear.outputs[0], cull.inputs[2]), link(cull.outputs[0], out.inputs[0])
    if "Lantern" in mat.name:
        link(base, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.6
    if mat.name == "Paper_Window" and hasattr(base, "is_linked"):   # oiled paper passes daylight
        tr = new("ShaderNodeBsdfTranslucent")
        link(base, tr.inputs[0])
        ms = new("ShaderNodeMixShader")
        ms.inputs[0].default_value = .55
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        link(bsdf.outputs[0], ms.inputs[1]), link(tr.outputs[0], ms.inputs[2]), link(ms.outputs[0], out.inputs[0])


def review(spec):
    name, _, only = spec.partition(":")
    data = load(name)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    objs = [m.to_object() for m in data["meshes"]]
    preview._materials()
    for mat in bpy.data.materials:
        dress(mat)
    scene = bpy.context.scene
    side = data["side"]
    g = data["grade"]
    ground = bpy.data.materials.get("Stone_Paver") or bpy.data.materials.new("Stone_Paver")
    bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, g[side]))
    plane = bpy.context.object
    plane.data.materials.append(ground)
    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    night = "night" in opts
    bg.inputs[0].default_value = (.62, .7, .8, 1)
    bg.inputs[1].default_value = .012 if night else .9
    sun = bpy.data.objects.new("S", bpy.data.lights.new("S", "SUN"))
    az = {"S": 35, "W": -55, "E": 120, "N": 160}[side]
    sun.data.energy, sun.data.angle = (0 if night else 2.6), .03
    sun.rotation_euler = (math.radians(42), 0, math.radians(float(opts.get("az", az))))
    scene.collection.objects.link(sun)
    r = math.radians(data["yaw"])
    for row in data["tables"]["lights_landmarks"]:
        e, s, h = frame.plan(*row["at"])
        de, ds = e - data["lot"][0], s - data["lot"][1]
        x, y = de * math.cos(r) + ds * math.sin(r), -(-de * math.sin(r) + ds * math.cos(r))
        lt = bpy.data.objects.new("L", bpy.data.lights.new("L", "POINT"))
        lt.data.energy, lt.data.color, lt.data.shadow_soft_size = row["lumens"] * .055, (1, .55, .24), .12
        lt.location = (x, y, h - data["floor"])
        scene.collection.objects.link(lt)
    scene.render.engine = "CYCLES"
    gpu(scene)
    scene.cycles.samples = int(opts.get("samples", 40))
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.render.use_persistent_data = True
    scene.render.resolution_x, scene.render.resolution_y = map(int, opts.get("size", "1120x630").split("x"))
    scene.view_settings.view_transform = "AgX"
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
    cam.data.clip_start, cam.data.clip_end = .05, 5000
    scene.collection.objects.link(cam)
    scene.camera = cam
    for v in data["views"]:
        if only and v["name"] not in only.split(","):
            continue
        plane.hide_render = not v.get("ground", True)
        cam.location, cam.data.angle = v["eye"], math.radians(v["lens"])
        cam.rotation_euler = (Vector(v["target"]) - Vector(v["eye"])).to_track_quat("-Z", "Y").to_euler()
        inside = v.get("inside", v["name"] not in ("approach", "oblique", "steps", "threshold", "back", "side", "far"))
        scene.view_settings.exposure = float(opts.get("ev", v.get("ev", 2.4 if inside else .1)))
        scene.render.filepath = str(ROOT / "Saved" / "Landmarks" / f"{name}_{v['name']}{'_night' if night else ''}.png")
        bpy.ops.render.render(write_still=True)


def culls(name):
    """First-hit back faces, grouped by mesh, slot and half-metre cell. Thin paper and cords are solid here, so nothing is exempt."""
    from collections import Counter
    import numpy as np
    from mathutils.bvhtree import BVHTree
    data = load(name)
    verts, faces, own, base = [], [], [], 0
    for m in data["meshes"]:
        verts += np.vstack(m.v).tolist()
        for f, k in zip(m.faces, m.fmat):
            for i in range(1, len(f) - 1):
                faces.append((f[0] + base, f[i] + base, f[i + 1] + base))
                own.append((m.name.split("_")[-1], m.slots[k]))
        base += m.count
    tree = BVHTree.FromPolygons(verts, faces, all_triangles=True)
    eyes = []
    for r in data["rooms"]["rooms"]:
        e0, s0, e1, s1 = r["rect"]
        for x in np.linspace(e0 + .5, e1 - .5, max(2, int((e1 - e0) / 2.2))):
            for y in np.linspace(-s1 + .5, -s0 - .5, max(2, int((s1 - s0) / 2.2))):
                eyes += [(x, y, r["floor"] + 1.6), (x, y, r["floor"] + .5)]
    P = np.array(verts)
    lo, hi, g = P.min(0), P.max(0), min(data["grade"].values())
    c = (lo + hi) / 2
    for q in np.linspace(0, 2 * math.pi, 28, endpoint=False):
        for k, z in ((1.25, g + 1.6), (2.1, g + 1.6), (1.6, hi[2] + 6)):
            eyes.append((c[0] + math.cos(q) * (hi[0] - lo[0]) * .5 * k + math.cos(q) * 2, c[1] + math.sin(q) * (hi[1] - lo[1]) * .5 * k + math.sin(q) * 2, z))
    n = int(opts.get("rays", 1500))
    i = np.arange(n) + .5
    ph, th = np.arccos(1 - 2 * i / n), math.pi * (1 + 5 ** .5) * i
    dirs = np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1)
    hits, buried, bad, where = 0, 0, Counter(), {}
    for j, e in enumerate(eyes):
        a = j * .618
        R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        cast = [(d, tree.ray_cast(Vector(e), Vector(d))) for d in dirs @ R.T]
        near = [h for d, h in cast if h[0] is not None and h[3] < .9 and h[1].dot(Vector(d)) > .02]
        if len(near) > .1 * n:                      # the eye stands inside a stove or a shelf, where no camera goes
            buried += 1
            continue
        for d, (loc, nrm, idx, dist) in cast:
            if loc is None or dist < .05:
                continue
            hits += 1
            if nrm.dot(Vector(d)) > .02:
                key = (*own[idx], *(round(v * 2) / 2 for v in loc))
                bad[key] += 1
                where[key] = tuple(round(v, 2) for v in e)
    total = sum(bad.values())
    print(f"CULLS {name}: {total} of {hits} rays meet a back face ({total / max(hits, 1):.3%}) from {len(eyes) - buried} eyes, {buried} inside solids skipped", flush=True)
    by = Counter()
    for k, v in bad.items():
        by[k[:2]] += v
    print("   ", dict(by.most_common(8)))
    for k, v in bad.most_common(int(opts.get("top", 10))):
        print("   ", v, *k, "from", where[k])


if mode == "culls":
    for name in rest or NAMES:
        culls(name)
elif mode == "export":
    rows = []
    only = set(opts["only"].split(",")) if "only" in opts else set()
    for name in rest or NAMES:
        for m in load(name)["meshes"]:
            if only and m.name not in only:
                continue
            row = m.export("Landmarks", collision="hulls")
            rows.append(row)
            print("exported", row["name"], row["triangles"], row["hulls"], flush=True)
    missing = only - {row["name"] for row in rows}
    if missing:
        raise ValueError(f"Unknown landmark meshes: {sorted(missing)}")
    write_manifest("Landmarks", rows, partial=bool(rest or only))
else:
    for spec in rest or NAMES:
        review(spec)
