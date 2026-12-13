"""ART-016 Shuangjin eye-level willows. Run after legacy valley generation:
Blender 5.2 -b --factory-startup --python-exit-code 1 -P tools/dcc/build_foliage.py -- --render

Retain the valley FBX unit convention, two slots, wind channels and capsule.
The leaf atlas is unchanged. Every spray starts on a persistent winter branch.
"""
import argparse
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common_fbx as fbx
from build_shuangjin_world_infra import PREVIEWS, ROOT, render, stable_fbx_metadata
from build_willow_trees import WILLOW_STRIP_US
from dcc_common import append_three_col_ribbon_faces, eval_cubic_bezier

UP = Vector((0, 0, 1))


def direction(angle):
    return Vector((math.cos(angle), math.sin(angle), 0))


class Willow:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.mesh = bmesh.new()
        self.uv = self.mesh.loops.layers.uv.new('UVMap')
        self.tag = self.mesh.faces.layers.int.new('RegionTag')

    def limb(self, points, root, tip, sides):
        radii = [tip+(root-tip)*(1-i/(len(points)-1))**1.25 for i in range(len(points))]
        fbx.add_bark_tube(self.mesh, self.uv, self.tag, points, radii, sides=sides)

    def spray(self, origin, angle, length, reach):
        """Twist a cupped, tapering spray about a bowed midrib, tip free."""
        rng = self.rng
        twist = rng.uniform(-1.23, 1.23)
        width = min(.57, length*rng.uniform(.168, .231))
        drift = direction(angle+1.57)*rng.uniform(-.36, .36)
        rows = []
        for i in range(6):
            t = i/5
            outward = direction(angle+t*twist)
            right = outward.cross(UP)
            centre = origin + direction(angle)*reach*t*(2-t) + drift*t*t - UP*(length*t**1.33)
            half = width*(.24+.29*math.sin(math.pi*t**.74))
            rows.append(tuple(self.mesh.verts.new(centre + right*(side*half) - outward*(abs(side)*half*.35))
                              for side in (-1, 0, 1)))
        append_three_col_ribbon_faces(self.mesh, (self.uv,self.tag,1), rows,
                                      rng.choice(WILLOW_STRIP_US), (.986,.014))

    def cascade(self, origin, angle, length):
        rng = self.rng
        out = direction(angle)*rng.uniform(.53, 1.19)
        breeze = Vector((rng.uniform(.08,.51),rng.uniform(-.3,.3),0))
        path = eval_cubic_bezier(origin, origin+out*.82+UP*.31,
                                 origin+out+breeze*.2-UP*(length*.44),
                                 origin+out+breeze-UP*length, 8)
        self.limb(path,.024,.0024,4)
        # A short, splayed fork softens the bare profile rather than ending
        # every switch at the same elevation or with the same radius.
        side = rng.choice((-1,1))
        fork = direction(angle+side*1.31)*rng.uniform(.24,.53)
        twig = eval_cubic_bezier(path[3],path[3]+fork-UP*.21,path[4]+fork*1.2,
                                 path[5]+fork+breeze*.2, 5)
        self.limb(twig,.009,.0019,3)
        self.spray(origin, angle, min(2.85,length*.8), out.length)
        self.spray(path[1], angle-side*.92, min(2.36,length*.74), .64)
        self.spray(path[3], angle+side*.96, length*.65, fork.length)
        self.spray(path[5], angle-side*.67, length*.57, .34)

    def grow(self, height, radius, girth, lean, count):
        rng = self.rng
        # Start vertically, so the whole flared foot sits flat at datum.
        trunk = [Vector((0,0,0)), Vector((0,0,.24))]
        for i in range(1,13):
            t = i/12
            trunk.append(Vector((lean*t**1.5+.25*math.sin(math.pi*t)**2,
                                 .18*math.sin(math.tau*t), .24+height*.47*t)))
        radii = [girth*1.45,girth*1.18]+[girth*(1-.53*i/12) for i in range(1,13)]
        fbx.add_bark_tube(self.mesh,self.uv,self.tag,trunk,radii,sides=16,world_texel_density_pxm=372)
        # Stagger the crown into a low riverside fan and a higher inner fan.
        for i in range(count):
            high = i >= count-4
            angle = i*2.4+rng.uniform(-.28,.28)
            root = trunk[-1] if high else trunk[7+i%6]
            span = radius*rng.uniform(.32,.48) if high else radius*rng.uniform(.56,.76)
            out = direction(angle)*span
            rise = height*(rng.uniform(.54,.65) if high else rng.uniform(.34,.52))
            path = eval_cubic_bezier(root,root+out*.16+UP*(rise*.87),
                                     root+out*.72+UP*rise,root+out+UP*(rise*.4),11)
            self.limb(path,.13 if high else .176,.018,8)
            for j in (4,5,6,7):
                self.spray(path[j],angle+(-1)**j*.84,2.53,1.03)
            for index in (6,10):
                length = min(path[index].z-1.26,rng.uniform(2.75,5.18))
                self.cascade(path[index],angle,length)
            for j,sign in ((4,-1),(7,1)):
                az = angle+sign*rng.uniform(.48,1.26)
                off = direction(az)*rng.uniform(1.32,2.24)
                p = path[j]
                twig = eval_cubic_bezier(p,p+off*.21+UP*1.18,p+off*.83+UP*.95,p+off-UP*.44,7)
                self.limb(twig,.063,.013,6)
                self.spray(twig[2],az-sign*.85,2.13,.77)
                for k in (3,6):
                    length = min(twig[k].z-rng.uniform(1.05,2.7),rng.uniform(3.2,5.65))
                    self.cascade(twig[k],az,max(1.6,length))
        fbx.normalize_foliage_bounds(self.mesh,height,radius)


def build(index, height, radius, girth, lean, count, budget, seed):
    name = f'SM_Tree_Willow_{index:02}'
    fbx.reset_scene_cm()
    tree = Willow(seed+index)
    tree.grow(height,radius,girth,lean,count)

    def normal(p, face, tag):
        radial = Vector((p.x-lean*.55,p.y,max(1.5,p.z*.48)))
        return (radial.normalized()+face*.12+UP*.16).normalized()

    def wind(p, uv, leaf):
        h = min(1,max(0,p.z/height))
        phase = .5+math.atan2(p.y,p.x)/math.tau
        sway = max(0,(.986-uv[1])/.972)**1.32 if leaf else .36*h**1.5
        return sway,phase,leaf,.24+.76*h

    slots = ['MI_Bark_Willow_Wrap','MI_Foliage_Willow_Clamp']
    obj = fbx.finalize_render_mesh(tree.mesh,name,slots[0],'WindWeights',wind,
                                   leaf_normal_fn=normal,material_slots=slots)
    tris = len(obj.data.polygons)
    density,ratio = fbx.compute_wrap_uv_metrics(obj.data,slot_index=0,texture_size_px=1024)
    print(f'{name}: {tris}/{budget} tris, {density:.1f} px/m, {ratio:.2f}:1',flush=True)
    if tris > budget or not 128 <= density <= 512 or ratio > 2.2:
        raise ValueError(name)
    hull = fbx.create_capsule_collision(f'UCP_{name}_01',girth*1.15,height*.418)
    hull.hide_render = True
    fbx.export_ue5_fbx(ROOT/'Staging/Meshes/Foliage'/f'{name}.fbx')
    return obj


def preview(obj, samples):
    render(obj,'Foliage',samples)
    scene = bpy.context.scene
    scene.view_layers[0].material_override = None
    scene.camera.data.type = 'PERSP'
    scene.camera.location = Vector((790,-1100,175))
    scene.camera.rotation_euler = (Vector((0,0,565))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    bark = obj.data.materials[0].node_tree
    image = next(node for node in bark.nodes if node.type == 'TEX_IMAGE')
    bark.links.new(image.outputs['Color'],bark.nodes['Principled BSDF'].inputs['Base Color'])
    shader = obj.data.materials[1].node_tree.nodes['Principled BSDF']
    shader.id_data.links.remove(shader.inputs['Alpha'].links[0])
    shader.inputs['Alpha'].default_value = 0
    scene.render.filepath = str(PREVIEWS/f'{obj.name}_winter.png')
    bpy.ops.render.render(write_still=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed',type=int,default=20260116)
    parser.add_argument('--samples',type=int,default=4)
    parser.add_argument('--render',action='store_true')
    parser.add_argument('-NoProfile','-NonInteractive',action='store_true',help=argparse.SUPPRESS)
    args = parser.parse_args(fbx.parse_script_args())
    with stable_fbx_metadata():
        for variant in ((1,12.5,7.2,.52,.95,12,20000),(2,10.,6.4,.44,1.65,11,18000)):
            obj = build(*variant,args.seed)
            if args.render:
                preview(obj,args.samples)


if __name__ == '__main__':
    main()
