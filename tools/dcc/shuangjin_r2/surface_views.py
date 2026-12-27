"""Render the surface stage alone, and the same view with the lamp on either side. Run in Blender.

    python -B slot.py blender surface_views.py -- --ids 24 --views torso legs --lamps review left right

"review" is the light of views.py. "left" and "right" leave one lamp on, so a
fold that is only paint stays put between the two pictures. "shade" is the cool,
even light under a roof, where dark cloth is hardest to tell apart.
"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy

import build
import studio
import views


SHADE = (.62, .80, 1., 1.), .70        # Sky under a roof. Face, blue vest and flax sleeve match the Unreal lab's open shade


def lamp(ctx, side):
    """One warm lamp from the wearer's left or right with a little sky, or only a dim blue sky."""
    views.lights(ctx, 32)
    sky = bpy.data.worlds['Overcast'].node_tree.nodes['Background'].inputs
    for obj in bpy.data.objects:
        if obj.type == 'LIGHT':
            obj.hide_render = obj.name != 'Window' or side == 'shade'
    if side == 'shade':
        for link in list(sky[0].links):
            bpy.data.worlds['Overcast'].node_tree.links.remove(link)
        sky[0].default_value, sky[1].default_value = SHADE
        return
    key = bpy.data.objects['Window']
    key.location = ((-3.1 if side == 'left' else 3.1), -1.5, 2.4)
    key.data.size = key.data.size_y = 1.1
    key.data.energy = 620
    studio.aim(key, (0., 0., 1.1))
    sky[1].default_value = .22


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', type=int, nargs='+', required=True)
    ap.add_argument('--views', nargs='+', default=['torso', 'legs'])
    ap.add_argument('--lamps', nargs='+', default=['review'], choices=['review', 'left', 'right', 'shade'])
    ap.add_argument('--stages', nargs='+', default=['face', 'surface'], help='face brings in the face map, with the front of hats')
    ap.add_argument('--folder', default='surface')
    ap.add_argument('--samples', type=int, default=40)
    ap.add_argument('--pixels', type=int, default=1440)
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:])
    studio.setup()
    for i in args.ids:
        ctx = build.build(i, args.stages)
        for side in args.lamps:
            if side != 'review':
                lamp(ctx, side)
            views.shoot(ctx, args.views, args.folder + ('' if side == 'review' else f'_{side}'), args.samples, args.pixels)


if __name__ == '__main__':
    main()
