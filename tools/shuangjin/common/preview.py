"""Quick Blender review renders with stand-in materials. Import from builder scripts running in Blender.

  from tools.shuangjin.common import preview
  preview.shoot([mesh.to_object()], "Saved/Previews/arch/house.png", eye=(12, -14, 1.7), target=(0, 0, 3))
Stand-in colours follow each slot. These judge form, scale and value grouping, never final lighting.
"""
from __future__ import annotations

import math
from pathlib import Path

TONES = {
    "Timber_Dark": (.045, .032, .024), "Timber_Worn": (.13, .085, .055), "Timber_Pale": (.28, .19, .11),
    "Timber_Lacquer": (.05, .02, .015), "Plaster_Lime": (.55, .51, .43), "Plaster_Damp": (.3, .28, .23),
    "Stone_Ashlar": (.19, .19, .18), "Stone_Rubble": (.17, .155, .13), "Stone_Paver": (.15, .155, .155),
    "Stone_Step": (.2, .2, .19), "Stone_Pale": (.5, .46, .37), "Brick_Grey": (.16, .16, .155),
    "Tile_Roof": (.05, .055, .06), "Tile_Ridge": (.045, .048, .052), "Paper_Window": (.62, .5, .3),
    "Paper_Lantern": (.7, .45, .18), "Paper_Lantern_Red": (.55, .06, .03), "Paper_Plain": (.6, .56, .47),
    "Cloth_Flax": (.42, .36, .26), "Cloth_Indigo": (.04, .07, .15), "Cloth_Ochre": (.42, .24, .07),
    "Cloth_Sail": (.32, .24, .15), "Rope": (.3, .22, .12), "Wicker": (.27, .17, .08), "Bamboo": (.32, .28, .13),
    "Straw": (.42, .33, .16), "Iron": (.05, .05, .05), "Bronze": (.16, .13, .07), "Ceramic_Celadon": (.27, .38, .32),
    "Ceramic_Brown": (.13, .065, .035), "Lacquer_Cinnabar": (.3, .03, .015), "Ink_Black": (.01, .01, .01),
    "Ember": (1, .25, .04), "Food_Mixed": (.4, .25, .1), "Earth": (.12, .085, .055), "Gravel": (.2, .19, .17),
    "Turf": (.075, .1, .035), "Mud_Tidal": (.07, .06, .045), "Rock_Cliff": (.13, .125, .115), "Moss": (.05, .08, .02),
    "Bark": (.09, .065, .045), "Water": (.015, .045, .045),
}


def _materials():
    import bpy
    for mat in bpy.data.materials:
        tone = TONES.get(mat.name, (.06, .1, .03))
        mat.use_nodes = True
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (*tone, 1)
            bsdf.inputs["Roughness"].default_value = .12 if mat.name == "Water" else .75


def shoot(objects, out, eye, target, lens_deg: float = 60.0, size=(1280, 720), sun=(50, 35), samples: int = 48,
          ground: float | None = 0.0) -> None:
    """Render with Cycles on the CPU. sun is (elevation, azimuth) in degrees. ground adds a plane at that height."""
    import bpy
    from mathutils import Vector
    scene = bpy.context.scene
    extra = []
    if ground is not None:
        bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, ground))
        extra.append(bpy.context.object)
        extra[-1].data.materials.append(bpy.data.materials.get("Stone_Paver") or bpy.data.materials.new("Stone_Paver"))
    _materials()
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value = (.62, .7, .8, 1)
    bg.inputs[1].default_value = .8
    light = bpy.data.objects.new("PreviewSun", bpy.data.lights.new("PreviewSun", "SUN"))
    light.data.energy, light.data.angle = 3.2, .02
    light.rotation_euler = (math.radians(90 - sun[0]), 0, math.radians(sun[1]))
    cam = bpy.data.objects.new("PreviewCam", bpy.data.cameras.new("PreviewCam"))
    cam.data.angle = math.radians(lens_deg)
    cam.data.clip_end = 5000
    cam.location = eye
    cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
    for ob in (light, cam):
        scene.collection.objects.link(ob)
        extra.append(ob)
    scene.camera = cam
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.view_settings.view_transform = "AgX"
    out = Path(out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    for ob in extra:
        bpy.data.objects.remove(ob, do_unlink=True)
