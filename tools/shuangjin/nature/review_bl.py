"""Review renders of cached Nature meshes. python tools/shuangjin/common/dcc.py blender tools/shuangjin/nature/review_bl.py <scene.json> [more.json]

scene.json: {"items": [{"mesh", "at": [x, y, z], "rot": deg, "scale": 1}], "shots": [{"out", "eye", "target", "fov"}],
             "ground": 0 | null, "figure": [x, y, z], "haze": metres, "sun": [elevation, azimuth], "sky": 0..}
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from tools.shuangjin.common.preview import TONES  # noqa: E402
from tools.shuangjin.nature.geo import ROOT, load  # noqa: E402

TEX = ROOT / "Staging/Crossings/Textures"
LEAF = ("Leaf_Broad", "Leaf_Willow", "Leaf_Pine", "Leaf_Bamboo", "Leaf_Persimmon", "Leaf_Maple", "Grass_Blade", "Reed")
TILE = {"Rock_Cliff": 4.0, "Bark": (.8, 1.6), "Moss": 1.5, "Turf": 3.0}


def tex(name, colour=True):
    for f in (TEX / name, ROOT / "Saved/nature/standin" / name):
        if f.is_file():
            im = bpy.data.images.load(str(f), check_existing=True)
            im.colorspace_settings.name = "sRGB" if colour else "Non-Color"
            return im
    return None


def material(mat, haze, far):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    link = nt.links.new
    name = mat.name.split(".")[0]
    tone = TONES.get(name, (.06, .1, .03))
    bsdf.inputs["Roughness"].default_value = .1 if name == "Water" else .7
    bsdf.inputs["Specular IOR Level"].default_value = .3
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    link(vc.outputs[0], sep.inputs[0])
    uv = nt.nodes.new("ShaderNodeUVMap")
    colour = None
    surf = bsdf.outputs[0]

    def mix(a, b, f, mode="MIX"):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type, n.blend_type = "RGBA", mode
        for sock, v in ((n.inputs[6], a), (n.inputs[7], b), (n.inputs[0], f)):
            if hasattr(v, "is_output"):
                link(v, sock)
            else:
                sock.default_value = v
        return n.outputs[2]

    def scaled(sock, k, add=0.0):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = "MULTIPLY_ADD"
        link(sock, n.inputs[0])
        n.inputs[1].default_value, n.inputs[2].default_value = k, add
        return n.outputs[0]

    def hazed(sock):
        if not haze:
            return sock
        cd = nt.nodes.new("ShaderNodeCameraData")
        ex = nt.nodes.new("ShaderNodeMath")
        ex.operation = "POWER"
        ex.inputs[0].default_value = math.e
        link(scaled(cd.outputs[2], -1 / haze), ex.inputs[1])
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs[0].default_value = (.56, .62, .68, 1)
        em.inputs[1].default_value = .75
        hz = nt.nodes.new("ShaderNodeMixShader")
        link(ex.outputs[0], hz.inputs[0])
        link(em.outputs[0], hz.inputs[1])
        link(sock, hz.inputs[2])
        return hz.outputs[0]

    img = tex(f"T_{name}_D.png")
    if img and not (far and name in ("Moss", "Turf", "Rock_Cliff")):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        tl = TILE.get(name, 2.0)
        tl = tl if isinstance(tl, tuple) else (tl, tl)
        if name in LEAF:
            link(uv.outputs[0], t.inputs[0])
        else:
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (1 / tl[0], 1 / tl[1], 1)
            link(uv.outputs[0], mp.inputs[0])
            link(mp.outputs[0], t.inputs[0])
        colour = t.outputs[0]
        nrm = tex(f"T_{name}_N.png", False)
        if nrm and name not in LEAF:
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = nrm
            link(mp.outputs[0], tn.inputs[0])
            nm = nt.nodes.new("ShaderNodeNormalMap")
            link(tn.outputs[0], nm.inputs[1])
            link(nm.outputs[0], bsdf.inputs["Normal"])
        if name in LEAF:
            c = mix(colour, (1.35, 1.12, .62, 1), scaled(sep.outputs[1], .4), "MULTIPLY")
            colour = mix(c, (.42, .5, .48, 1), scaled(sep.outputs[2], .75), "MULTIPLY")
            link(colour, bsdf.inputs["Base Color"])
            tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
            link(colour, tr.inputs[0])
            ms = nt.nodes.new("ShaderNodeMixShader")
            ms.inputs[0].default_value = .35
            link(bsdf.outputs[0], ms.inputs[1])
            link(tr.outputs[0], ms.inputs[2])
            tp = nt.nodes.new("ShaderNodeBsdfTransparent")
            cut = nt.nodes.new("ShaderNodeMath")
            cut.operation = "GREATER_THAN"
            cut.inputs[1].default_value = .4
            link(t.outputs[1], cut.inputs[0])
            ma = nt.nodes.new("ShaderNodeMixShader")
            link(cut.outputs[0], ma.inputs[0])
            link(tp.outputs[0], ma.inputs[1])
            link(hazed(ms.outputs[0]), ma.inputs[2])
            surf = ma.outputs[0]
    if colour is None:
        colour = mix((*tone, 1), (*tone, 1), 0.0)
    if name not in LEAF:
        green = (.045, .07, .022, 1)
        if name not in ("Moss", "Water") and not name.startswith(("Cloth", "Paper")):
            colour = mix(colour, green, scaled(sep.outputs[2], .8))
        if name != "Bark":
            colour = mix(colour, (.25, .23, .2, 1), scaled(sep.outputs[0], .85), "MULTIPLY")
            colour = mix(colour, (1.7, 1.6, 1.4, 1), scaled(sep.outputs[1], .5), "MULTIPLY")
        link(colour, bsdf.inputs["Base Color"])
    if not (name in LEAF and img):
        surf = hazed(surf)
    link(surf, out.inputs[0])


def placed(opt):
    """Rows of the placement table inside a circle: {"at": [e, s], "r": metres, "only": substring list}."""
    rows = json.loads((ROOT / "Staging/Crossings/Placements/nature.json").read_text(encoding="utf-8"))["rows"]
    out = []
    x0, y0 = (opt["at"][0] - 225) * 100, (opt["at"][1] - 275) * 100
    for r in rows:
        if r["mesh"].startswith(("SM_Vista_", "SM_CliffFace", "SM_Ivy")) and "Junk" not in r["mesh"]:
            continue
        if opt.get("only") and not any(k in r["mesh"] for k in opt["only"]):
            continue
        d = math.hypot(r["at"][0] - x0, r["at"][1] - y0) / 100
        cull = r.get("cull", 0) / 100
        if d < opt["r"] and (not cull or d < cull * 1.1):
            p, y, q = (math.radians(r.get(k, 0)) for k in ("pitch", "yaw", "roll"))
            out.append({"mesh": r["mesh"], "at": [r["at"][0] / 100, -r["at"][1] / 100, r["at"][2] / 100], "scale": r.get("scale", 1),
                        "euler": [math.degrees(q), math.degrees(-p), math.degrees(-y)]})
    print("placed", len(out), flush=True)
    return out


STAGED = {}


def staged(opt, sc):
    """The other builders' real exports: {"at": [e, s], "r": metres, "tables": [...], "groups": [...]}. Groups are in-place meshes."""
    import numpy as np
    man = {}
    for f in (ROOT / "Staging/Crossings/Manifest").glob("*.json"):
        for r in json.loads(f.read_text(encoding="utf-8"))["meshes"]:
            man[r["name"]] = r
    x0, y0 = opt["at"][0] - 225, 275 - opt["at"][1]
    want = []
    for r in man.values():
        if r["group"] in opt.get("groups", []):
            dx = max(r["min"][0] - x0, x0 - r["max"][0], 0)
            dy = max(r["min"][1] - y0, y0 - r["max"][1], 0)
            if math.hypot(dx, dy) < opt["r"]:
                want.append((r["name"], {}))
    for t in opt.get("tables", []):
        f = ROOT / f"Staging/Crossings/Placements/{t}.json"
        if f.is_file():
            for r in json.loads(f.read_text(encoding="utf-8"))["rows"]:
                if r["mesh"] not in man:
                    continue
                q = man[r["mesh"]]
                e, n = r["at"][0] / 100, -r["at"][1] / 100
                dx, dy = max(q["min"][0] + e - x0, x0 - q["max"][0] - e, 0), max(q["min"][1] + n - y0, y0 - q["max"][1] - n, 0)
                if math.hypot(dx, dy) < opt["r"] and not any(k in r["mesh"] for k in ("Interior", "Fixtures")):
                    want.append((r["mesh"], r))
    for name, r in want:
        if name not in STAGED:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=str(ROOT / "Staging/Crossings" / man[name]["file"]), use_custom_normals=True)
            new = [o for o in bpy.data.objects if o not in before]
            keep = [o for o in new if not o.name.startswith("UCX")]
            for o in new:
                if o not in keep:
                    bpy.data.objects.remove(o)
            bpy.context.view_layer.update()
            me = keep[0].data
            me.transform(keep[0].matrix_world)
            size = max(v for v in (np.array(man[name]["max"]) - np.array(man[name]["min"])))
            co = np.zeros(len(me.vertices) * 3, "f4")
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            print("fbx", name, "span ratio %.3f" % (float(np.ptp(co, 0).max()) / size), [c.name for c in me.color_attributes], flush=True) if len(STAGED) < 3 else None
            for o in keep:
                bpy.data.objects.remove(o)
            STAGED[name] = me
        ob = bpy.data.objects.new("s", STAGED[name])
        a = r.get("at", (0, 0, 0))
        ob.location = (a[0] / 100, -a[1] / 100, a[2] / 100)
        ob.rotation_euler = (0, 0, math.radians(-r.get("yaw", 0)))
        k = r.get("scale", 1)
        ob.scale = (k, k, k) if isinstance(k, (int, float)) else k
        sc.collection.objects.link(ob)
    print("staged", len(want), flush=True)


def main(path):
    cfg = json.loads(Path(path).read_text(encoding="utf-8"))
    sc = bpy.context.scene
    objs = {}
    STAGED.clear()
    if cfg.get("staged"):
        staged(cfg["staged"], sc)
    groups = {"@vista": sorted(p.stem for p in (ROOT / "Saved/nature/cache").glob("SM_Vista_*.pkl") if "Junk" not in p.stem and "Lights" not in p.stem),
              "@cliffs": sorted(p.stem for p in (ROOT / "Saved/nature/cache").glob("SM_CliffFace_*.pkl")),
              "@ivy": sorted(p.stem for p in (ROOT / "Saved/nature/cache").glob("SM_Ivy_*.pkl")),
              "@town": ["Review_Ground", "Review_Ground_Far", "Review_Town"]}
    cfg["items"] = [{**it, "mesh": n} for it in cfg["items"] for n in groups.get(it["mesh"], [it["mesh"]])]
    if cfg.get("placement"):
        cfg["items"] += placed(cfg["placement"])
    for it in cfg["items"]:
        if it["mesh"].startswith("SM_Ivy"):
            it["at"] = load(it["mesh"]).meta["at"]
        if it["mesh"] not in objs:
            m = load(it["mesh"])
            objs[it["mesh"]] = m.to_object()
            objs[it["mesh"]].hide_render = True
            print(m.name, m.triangles, "tris", [round(x, 2) for x in (*__import__("numpy").vstack(m.v).min(0), *__import__("numpy").vstack(m.v).max(0))], m.slots, flush=True)
        ob = bpy.data.objects.new("i", objs[it["mesh"]].data)
        ob.location = it.get("at", (0, 0, 0))
        ob.rotation_euler = [math.radians(a) for a in it.get("euler", (0, 0, it.get("rot", 0)))]
        s = it.get("scale", 1)
        ob.scale = (s, s, s) if isinstance(s, (int, float)) else s
        sc.collection.objects.link(ob)
    if cfg.get("ground", 0) is not None:
        bpy.ops.mesh.primitive_plane_add(size=cfg.get("groundSize", 400), location=(0, 0, cfg.get("ground", 0)))
        bpy.context.object.data.materials.append(bpy.data.materials.get("Stone_Paver") or bpy.data.materials.new("Stone_Paver"))
    if cfg.get("water") is not None:
        bpy.ops.mesh.primitive_plane_add(size=cfg.get("waterSize", 400), location=(0, 0, cfg["water"]))
        bpy.context.object.data.materials.append(bpy.data.materials.get("Water") or bpy.data.materials.new("Water"))
    for f in cfg.get("figures", []):
        x, y, z = f
        bpy.ops.mesh.primitive_cylinder_add(radius=.23, depth=1.45, location=(x, y, z + .72))
        bpy.context.object.data.materials.append(bpy.data.materials.get("Ink_Black") or bpy.data.materials.new("Ink_Black"))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=.13, location=(x, y, z + 1.6))
        bpy.context.object.data.materials.append(bpy.data.materials["Ink_Black"])
    for mat in bpy.data.materials:
        material(mat, cfg.get("haze"), cfg.get("far", False))
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (.62, .69, .77, 1), cfg.get("sky", 1.25)
    el, az = cfg.get("sun", (42, 35))
    li = bpy.data.objects.new("S", bpy.data.lights.new("S", "SUN"))
    li.data.energy, li.data.angle = cfg.get("sunEnergy", 4.2), .03
    li.rotation_euler = (math.radians(90 - el), 0, math.radians(az))
    sc.collection.objects.link(li)
    sc.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        pr.compute_device_type = "OPTIX"
        pr.get_devices()
        for d in pr.devices:
            d.use = d.type == "OPTIX"
        sc.cycles.device = "GPU"
    except Exception as ex:  # noqa: BLE001
        print("cpu", ex)
    sc.cycles.samples = cfg.get("samples", 40)
    sc.cycles.use_denoising = True
    sc.cycles.transparent_max_bounces = 24
    sc.cycles.max_bounces = 5
    sc.view_settings.view_transform = "AgX"
    for k, s in enumerate(cfg["shots"]):
        cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
        cam.data.angle = math.radians(s.get("fov", 60))
        cam.data.clip_end, cam.data.clip_start = 20000, .05
        cam.location = s["eye"]
        cam.rotation_euler = (Vector(s["target"]) - Vector(s["eye"])).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(cam)
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = s.get("size", cfg.get("size", (1280, 720)))
        sc.render.filepath = str((ROOT / s["out"]).resolve())
        bpy.ops.render.render(write_still=True)


for scene_file in sys.argv[sys.argv.index("--") + 1:]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    main(scene_file)
