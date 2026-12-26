"""Review renders of cached meshes with weathered stand-in materials that show the painted vertex colour."""
from __future__ import annotations

import json
import math

import numpy as np

from tools.shuangjin.common import frame, preview
from tools.shuangjin.infra import kit

EYE = 1.6
# name: (camera e, s, height above datum), (target e, s, h), lens degrees, mesh name patterns
VIEWS: dict[str, tuple] = {}


def view(name, cam, target, lens=62, show=("*",)):
    VIEWS[name] = (cam, target, lens, show)


def materials(wet=0.0):
    import bpy
    for mat in bpy.data.materials:
        tone = preview.TONES.get(mat.name, (.06, .1, .03))
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out, bsdf = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs[0], out.inputs[0])
        if mat.name == "Water":
            bsdf.inputs["Base Color"].default_value = (.02, .045, .045, 1)
            bsdf.inputs["Roughness"].default_value = .08
            nz, bump = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeBump")
            nz.inputs["Scale"].default_value = 1.6
            nz.inputs["Detail"].default_value = 4
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
            bump.inputs["Strength"].default_value = .35
            bump.inputs["Distance"].default_value = .25
            nt.links.new(nz.outputs[0], bump.inputs["Height"])
            nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
            continue
        vc, sep = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeSeparateColor")
        vc.layer_name = "Col"
        nt.links.new(vc.outputs[0], sep.inputs[0])
        geo, nz = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 7
        nz.inputs["Detail"].default_value = 8
        nz.inputs["Roughness"].default_value = .7
        nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])

        def mix(a, b, fac, kind="MIX"):
            n = nt.nodes.new("ShaderNodeMixRGB")
            n.blend_type = kind
            for sock, val in ((n.inputs[1], a), (n.inputs[2], b), (n.inputs[0], fac)):
                if hasattr(val, "is_linked") or val.__class__.__name__.startswith("NodeSocket"):
                    nt.links.new(val, sock)
                else:
                    sock.default_value = val
            return n.outputs[0]

        ramp = nt.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = .3, .7
        ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = .55, 1.5
        nt.links.new(nz.outputs[0], ramp.inputs[0])
        base = mix((*tone, 1), ramp.outputs[0], 1.0, "MULTIPLY")
        base = mix(base, (*(min(1, t * 1.5 + .02) for t in tone), 1), sep.outputs[1])
        g = nt.nodes.new("ShaderNodeMath")
        g.operation, g.inputs[1].default_value = "MULTIPLY", .75
        nt.links.new(sep.outputs[0], g.inputs[0])
        base = mix(base, (*(t * .32 + .004 for t in tone), 1), g.outputs[0])
        base = mix(base, (.035, .055, .014, 1), sep.outputs[2])
        nt.links.new(base, bsdf.inputs["Base Color"])
        rough = nt.nodes.new("ShaderNodeMapRange")
        rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = .78 - .35 * wet, .6 - .35 * wet
        nt.links.new(sep.outputs[1], rough.inputs[0])
        nt.links.new(rough.outputs[0], bsdf.inputs["Roughness"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .5, .006
        n2 = nt.nodes.new("ShaderNodeTexNoise")
        n2.inputs["Scale"].default_value, n2.inputs["Detail"].default_value = 45, 6
        nt.links.new(geo.outputs["Position"], n2.inputs["Vector"])
        nt.links.new(n2.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])


TILES: dict = {}


def terrain_tiles(mid, reach=130):
    """Show the surveyed terrain meshes near the view. False when they are not staged yet."""
    import bpy
    path = frame.STAGE / "Manifest/Terrain.json"
    if not path.is_file():
        return False
    for ob in TILES.values():
        ob.hide_render = True
    for r in json.loads(path.read_text(encoding="utf-8"))["meshes"]:
        lo, hi = np.array(r["min"]), np.array(r["max"])
        away = np.maximum(np.maximum(lo[:2] - mid[:2], mid[:2] - hi[:2]), 0)
        if np.linalg.norm(away) > reach:
            continue
        if r["name"] not in TILES:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=str(frame.STAGE / r["file"]))
            new = [o for o in bpy.data.objects if o not in before]
            for o in new:
                if o.type != "MESH" or o.name.startswith("UCX_"):
                    bpy.data.objects.remove(o)
                else:
                    TILES[r["name"]] = o
                    for i, s in enumerate(o.data.materials):
                        root = s.name.split(".")[0]
                        o.data.materials[i] = bpy.data.materials.get(root) or bpy.data.materials.new(root)
                    if o.data.color_attributes and "Col" not in o.data.color_attributes:
                        o.data.color_attributes[0].name = "Col"
        TILES[r["name"]].hide_render = False
    return True


def setting(c, t):
    """Survey ground and plain building masses round the camera, so a view is judged in place."""
    import bpy
    from tools.shuangjin.survey import ground
    mid = (np.array(c[:2]) * .6 + np.array(t[:2]) * .4)
    for step, half, inner in () if terrain_tiles(kit.P(*mid)) else ((.4, 34, 0), (2.0, 170, 33)):
        n = int(2 * half / step) + 1
        e, s = np.meshgrid(np.linspace(mid[0] - half, mid[0] + half, n), np.linspace(mid[1] - half, mid[1] + half, n))
        z = ground.subgrade(e, s)
        v = np.stack([e - 225, 275 - s, z], -1).reshape(-1, 3)
        idx = np.arange(n * n).reshape(n, n)
        f = np.stack([idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:], idx[:-1, :-1]], -1)
        if inner:
            ce, cs = (e[:-1, :-1] + e[1:, 1:]) / 2 - mid[0], (s[:-1, :-1] + s[1:, 1:]) / 2 - mid[1]
            f = f[(np.abs(ce) > inner) | (np.abs(cs) > inner)]
        me = bpy.data.meshes.new("Setting")
        me.from_pydata(v.tolist(), [], f.reshape(-1, 4).tolist())
        me.materials.append(bpy.data.materials.get("Turf") or bpy.data.materials.new("Turf"))
        ob = bpy.data.objects.new("Setting", me)
        bpy.context.scene.collection.objects.link(ob)
    m = kit.Mesh("SettingLots")
    for lot in frame.load_city()["lots"]:
        if math.dist((lot["e"], lot["s"]), mid) > 150:
            continue
        w, d, h = lot["w"], lot["d"], lot["storeys"] * 4
        o, r = kit.P(lot["e"], lot["s"], lot["floor"]), kit.rot_z(-lot["yaw"])
        m.box(o + (0, 0, h / 2 - .5), (w - .4, d - .4, h + 1), "Plaster_Damp", r, .05)
        ax = lot["roof"]["ridge"] == "w"
        a, b = (w / 2 + .5, d / 2 + .9) if ax else (w / 2 + .9, d / 2 + .5)
        rise = (d if ax else w) / 2 * .6
        q = [(-a, -b, h), (a, -b, h), (a, b, h), (-a, b, h)] + ([(-a, 0, h + rise), (a, 0, h + rise)] if ax else [(0, -b, h + rise), (0, b, h + rise)])
        f = [(0, 1, 5, 4), (2, 3, 4, 5), (3, 0, 4), (1, 2, 5), (3, 2, 1, 0)] if ax else [(1, 2, 5, 4), (3, 0, 4, 5), (0, 1, 4), (2, 3, 5), (3, 2, 1, 0)]
        m.add(np.array(q) @ r.T + o, f, "Tile_Roof", color=(.2, .1, .1, 0))
    if m.v:
        ob = m.to_object()
        ob.name = "SettingLots"


def cull():
    """Draw one side of a face only, as the engine does."""
    import bpy
    for mat in bpy.data.materials:
        if not mat.use_nodes or mat.name == "Water":
            continue
        nt = mat.node_tree
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        src = out.inputs[0].links[0].from_socket
        mix, clear, geo = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(geo.outputs["Backfacing"], mix.inputs[0])
        nt.links.new(src, mix.inputs[1])
        nt.links.new(clear.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs[0])


def run(names, size=(1280, 720), samples=40, mood="overcast"):
    import fnmatch
    import bpy
    from mathutils import Vector
    from tools.shuangjin.infra import views  # noqa: F401  registers every view
    if names == ["list"]:
        print("\n".join(VIEWS))
        return
    cache = {p.stem.split("__", 1)[1]: p for p in sorted(kit.CACHE.glob("*__*.sjc"))}
    tables = {}
    for t in ("infra",):
        path = frame.STAGE / "Placements" / f"{t}.json"
        if path.is_file():
            tables[t] = json.loads(path.read_text(encoding="utf-8"))["rows"]
    berth = frame.STAGE / "Placements/berths.json"
    if berth.is_file():
        tables["berths"] = json.loads(berth.read_text(encoding="utf-8"))["rows"]
    protos: dict[str, object] = {}
    scene = bpy.context.scene
    holder = bpy.data.collections.new("shown")
    scene.collection.children.link(holder)

    def proto(name):
        if name not in protos:
            group = cache[name].stem.split("__", 1)[0]
            ob = kit.load(group, name)[1].to_object()
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            protos[name] = ob
        return protos[name]

    wmat = bpy.data.materials.get("Water") or bpy.data.materials.new("Water")
    bpy.ops.mesh.primitive_plane_add(size=1600, location=(0, 0, 0))
    bpy.context.object.data.materials.append(wmat)
    world = bpy.data.worlds.new("Sky")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    grad, coord, sep = (world.node_tree.nodes.new(k) for k in ("ShaderNodeValToRGB", "ShaderNodeTexCoord", "ShaderNodeSeparateXYZ"))
    world.node_tree.links.new(coord.outputs["Generated"], sep.inputs[0])
    world.node_tree.links.new(sep.outputs[2], grad.inputs[0])
    world.node_tree.links.new(grad.outputs[0], bg.inputs[0])
    grad.color_ramp.elements[0].color, grad.color_ramp.elements[1].color = (.62, .66, .68, 1), (.36, .43, .5, 1)
    bg.inputs[1].default_value = .85
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    sun.data.energy, sun.data.angle = (1.1, .25) if mood == "overcast" else (3.4, .012)
    sun.rotation_euler = (math.radians(48), 0, math.radians(-62)) if mood == "overcast" else (math.radians(62), 0, math.radians(38))
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    scene.collection.objects.link(sun)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising = "CPU", samples, True
    scene.cycles.max_bounces, scene.cycles.transparent_max_bounces = 5, 24
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 1.15
    for name in names:
        if name not in VIEWS:
            continue
        c, t, lens, show = VIEWS[name]
        for ob in list(holder.objects):
            bpy.data.objects.remove(ob)

        for ob in list(bpy.data.objects):
            if ob.name.startswith("Setting"):
                bpy.data.objects.remove(ob)
        setting(c, t)
        eye = kit.P(*c)

        def near(r):
            f = cache[r["mesh"]].with_suffix(".box")
            if not f.is_file():
                return True
            b = np.array([float(v) for v in f.read_text().split()])
            at = np.array([r["at"][0], -r["at"][1], r["at"][2]]) / 100
            half = (b[3:] - b[:3]) / 2
            away = np.maximum(np.abs((b[3:] + b[:3]) / 2 + at - eye)[:2] - (half[:2] if not at.any() else half[:2].max()), 0)
            return float(np.linalg.norm(away)) < 95

        for rows in tables.values():
            for r in rows:
                if r["mesh"] not in cache or not any(fnmatch.fnmatch(r["mesh"], s) for s in show) or not near(r):
                    continue
                ob = bpy.data.objects.new(r["mesh"], proto(r["mesh"]).data)
                x, y, z = r["at"]
                ob.location = (x / 100, -y / 100, z / 100)
                ob.rotation_euler = (math.radians(r.get("roll", 0)), math.radians(-r.get("pitch", 0)), math.radians(-r["yaw"]))
                s = r.get("scale", 1)
                ob.scale = (s, s, s) if np.isscalar(s) else s
                holder.objects.link(ob)
        materials()
        cull()
        cam.location = kit.P(*c)
        cam.rotation_euler = (Vector(kit.P(*t)) - Vector(kit.P(*c))).to_track_quat("-Z", "Y").to_euler()
        cam.data.angle, cam.data.clip_end = math.radians(lens), 4000
        cam.data.clip_start = .05
        out = frame.ROOT / f"Saved/Previews/infra/{name}.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(out)
        bpy.ops.render.render(write_still=True)
        print("[infra] shot", out, flush=True)


def sheet(items, out, spacing, eye, target, lens=50, size=(1280, 720), samples=32, ground="Stone_Paver"):
    """Line up assets on a ground plane for a quick look, outside the city."""
    import bpy
    x = 0.0
    obs = []
    for name in items:
        path = next(kit.CACHE.glob(f"*__{name}.sjc"))
        ob = kit.load(*path.stem.split("__", 1))[1].to_object()
        ob.location = (x, 0, 0)
        x += spacing
        obs.append(ob)
    materials()
    shootlike(out, eye, target, lens, size, samples, ground)
    for ob in obs:
        bpy.data.objects.remove(ob)


def shootlike(out, eye, target, lens, size, samples, ground):
    import bpy
    from mathutils import Vector
    scene = bpy.context.scene
    mat = bpy.data.materials.get(ground) or bpy.data.materials.new(ground)
    bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, 0))
    plane = bpy.context.object
    plane.data.materials.append(mat)
    materials()
    world = scene.world or bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.6, .66, .7, 1), .8
    sun = bpy.data.objects.new("S", bpy.data.lights.new("S", "SUN"))
    sun.data.energy, sun.data.angle, sun.rotation_euler = 2.4, .06, (math.radians(50), 0, math.radians(35))
    cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
    cam.location, cam.data.angle = eye, math.radians(lens)
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(sun)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.engine, scene.cycles.device, scene.cycles.samples, scene.cycles.use_denoising = "CYCLES", "CPU", samples, True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.view_settings.view_transform, scene.view_settings.exposure = "AgX", .9
    p = frame.ROOT / f"Saved/Previews/infra/{out}.png"
    p.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(p)
    bpy.ops.render.render(write_still=True)
    for ob in (plane, sun, cam):
        bpy.data.objects.remove(ob)


SHEETS = {
    "boats": (["SM_Skiff", "SM_Lighter", "SM_Ferry"], 13, (8, -13, 5.0), (13, 0, .8), 62, "Water"),
    "junk": (["SM_Junk"], 1, (17, -20, 4.5), (0, 0, 5.2), 58, "Water"),
    "skiff_close": (["SM_Skiff"], 1, (5.2, -4.2, 2.1), (0, 0, .5), 58, "Water"),
}
