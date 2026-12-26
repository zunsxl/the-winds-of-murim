"""Blender step: the swatch corner with the real texture sets, dry daylight, no weather. A check of scale and grain while
Unreal is busy.  dcc.py blender tools/shuangjin/surface/look_bl.py"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.shuangjin.common.frame import ROOT, STAGE  # noqa: E402
from tools.shuangjin.surface.slots import SLOTS  # noqa: E402
OUT = STAGE / "Textures"

bpy.ops.import_scene.fbx(filepath=str(ROOT / "Saved/Crossings/swatch/Meshes/Swatch/SM_SwCorner.fbx"))
for mat in bpy.data.materials:
    slot = mat.name.split(".")[0]
    if slot not in SLOTS or not (OUT / f"T_{slot}_D.png").is_file():
        continue
    mat.use_nodes = True
    t = mat.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    uv, mp = t.nodes.new("ShaderNodeUVMap"), t.nodes.new("ShaderNodeMapping")
    w, h = SLOTS[slot]["size"]
    mp.inputs["Scale"].default_value = (1 / w, 1 / h, 1)
    t.links.new(uv.outputs[0], mp.inputs[0])

    def img(kind, data):
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(str(OUT / f"T_{slot}_{kind}.png"))
        n.image.alpha_mode = "CHANNEL_PACKED"
        if data:
            n.image.colorspace_settings.name = "Non-Color"
        t.links.new(mp.outputs[0], n.inputs[0])
        return n
    d, n, o = img("D", False), img("N", True), img("ORM", True)
    flip, nm, sep = t.nodes.new("ShaderNodeSeparateColor"), t.nodes.new("ShaderNodeNormalMap"), t.nodes.new("ShaderNodeSeparateColor")
    inv, com = t.nodes.new("ShaderNodeInvert"), t.nodes.new("ShaderNodeCombineColor")
    t.links.new(n.outputs[0], flip.inputs[0])
    t.links.new(flip.outputs[1], inv.inputs[1])                    # DirectX green to Blender green
    t.links.new(flip.outputs[0], com.inputs[0])
    t.links.new(inv.outputs[0], com.inputs[1])
    t.links.new(flip.outputs[2], com.inputs[2])
    t.links.new(com.outputs[0], nm.inputs[1])
    t.links.new(nm.outputs[0], b.inputs["Normal"])
    t.links.new(d.outputs[0], b.inputs["Base Color"])
    t.links.new(o.outputs[0], sep.inputs[0])
    t.links.new(sep.outputs[1], b.inputs["Roughness"])
s = bpy.context.scene
s.world = bpy.data.worlds.new("W")
s.world.use_nodes = True
bg = next(n for n in s.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value, bg.inputs[1].default_value = (.62, .72, .86, 1), .9
sun = bpy.data.objects.new("S", bpy.data.lights.new("S", "SUN"))
sun.data.energy, sun.data.angle, sun.rotation_euler = 3.4, .02, (math.radians(48), 0, math.radians(-38))
cam = bpy.data.objects.new("C", bpy.data.cameras.new("C"))
for o in (sun, cam):
    s.collection.objects.link(o)
s.camera = cam
s.render.engine, s.cycles.device, s.cycles.samples, s.cycles.use_denoising = "CYCLES", "CPU", 40, True
s.render.resolution_x, s.render.resolution_y = 1440, 810
s.view_settings.view_transform = "AgX"
for name, eye, target, fov in (("bl_wall", (-2.6, -5.6, 1.6), (-.6, 0, 1.3), 60), ("bl_bay", (.6, -4.7, 1.55), (3.3, -.4, 1.9), 62),
                               ("bl_paving", (-1.4, -6.2, 1.5), (.6, -2.6, -.1), 58), ("bl_shore", (-.6, -15.2, 1.5), (-1.4, -9.5, -.9), 66)):
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    cam.data.angle = math.radians(fov)
    s.render.filepath = str(ROOT / f"Saved/Previews/surface/{name}.png")
    bpy.ops.render.render(write_still=True)
print("LOOK OK")
