"""Inspect the skinned hair, ornaments and nape on the actual saved characters."""
import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import studio
from figure import Figure
from review import set_scene
from roster import PEOPLE

ANGLES = {'hair':(-31., 5.), 'hair_side':(79., 7.), 'hair_back':(-156., 12.)}


def targets(i, samples):
    if i == 25:
        source = studio.ART / 'HuaYan/SK_HuaYan_Shuangjin.blend'
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
        scene = bpy.context.scene
        return scene, Vector((0., -.019, 1.489)), .428
    p = PEOPLE[i-1]
    scene = set_scene(p,samples)
    with np.load(studio.REVIEW / f'fit_{i:02d}.npz') as a:
        f = Figure(p,a['v'])
    arm = next(obj for obj in scene.objects if obj.type == 'ARMATURE')
    bone = arm.pose.bones['head']
    pos = arm.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted()
    nose = pos @ Vector(f.nose*p.height)
    top = p.height + .036
    base = nose.z - (.224 if i in (3,19) else .152 if i in (9,14,22,24) else .125)
    span = top - base
    if i in (2,6,17):
        span = max(span,.555)
    return scene, Vector((nose.x, nose.y+.105, (base+top)*.5)), span


def shoot(i, args):
    folder = studio.REVIEW / args.folder / f'{i:02d}'
    folder.mkdir(parents=True, exist_ok=True)
    scene,target,span = targets(i,args.samples)
    scene.render.use_persistent_data = True
    scene.render.film_transparent = True
    scene.render.image_settings.compression = 10
    scene.render.filter_size = 1.
    scene.cycles.samples = args.samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = .014
    scene.cycles.adaptive_min_samples = min(18,args.samples)
    scene.cycles.transparent_max_bounces = 24
    scene.cycles.use_denoising = True
    scene.view_settings.exposure = -.36 if i == 25 else -.15
    # A tall narrow strip on the shadow side picks up the contour of the
    # plaits, loose ends and lifted hair against the rest of the head.
    source = bpy.data.lights.new('Silk bounce','AREA')
    source.shape = 'RECTANGLE'
    source.size,source.size_y = .53,1.55
    source.energy,source.color = 48.,(.78,.87,1.)
    strip = bpy.data.objects.new('Silk bounce',source)
    scene.collection.objects.link(strip)
    strip.location = target + Vector((-1.34,1.42,.41))
    studio.aim(strip,target)
    for label in args.views:
        angle,elev = ANGLES[label]
        if i in (7,10,13,18,23,24) and label != 'hair_back':
            angle *= -1
        if i in (2,6,17):
            elev = {'hair':-3.,'hair_side':-1.,'hair_back':1.}[label]
        studio.photo(scene,folder/(label+'.png'),target,2.,angle,elev,
                     args.pixels,args.pixels,span)
    print('GROOM', i, list(args.views), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids',type=int,nargs='+',default=list(range(1,26)))
    ap.add_argument('--samples',type=int,default=54)
    ap.add_argument('--pixels',type=int,default=1440)
    ap.add_argument('--folder',default='review')
    ap.add_argument('--views',choices=ANGLES,nargs='+',default=list(ANGLES))
    ap.add_argument('--reference',action='store_true')
    args = ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    studio.setup()
    if args.reference:
        studio.ART = studio.REVIEW / 'before_hair/art'
        if args.folder == 'review':
            args.folder = 'hair_reference'
    for i in args.ids:
        shoot(i,args)


if __name__ == '__main__':
    main()
