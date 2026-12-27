"""What the audit asks of Hua Yan's scene: her soles, her joints, and how far skin and costume stretch in the working poses.

Called by hero_deliver.py in Blender. The measures are those of check.py. Skin and costume are judged apart, each as a share
of its own surface, because the costume is locked: its stretch is only reported, with the place. Skin is what the red
channel of her mask marks, hands and legs included. The moulded hair and the locked strips belong to neither.
"""
from types import SimpleNamespace

import bpy
from mathutils import Matrix
import numpy as np

import core
import hero_core as hc
import rig_skin as skins
from pose_rig import Rig, SIDES


def poses(rig):
    """The ten working poses of the first pass beside the stance. They need only the line of her arms."""
    arms = {int(s): [rig.at(joint + '_' + tail) for joint in ('upperarm', 'lowerarm', 'hand', 'middle_03')] for tail, s in SIDES.items()}
    out = {'rest': np.tile(np.eye(4), (len(rig.names), 1, 1)), 'stance': rig.world().copy()}
    for name, turns in core.first_pass('verify').exercises(SimpleNamespace(arms=arms)).items():
        rig.reset()
        for joint, turn in turns.items():
            rig.set(joint, np.asarray(turn, 'd'))
        out[name] = rig.world().copy()
    return out


def strike(ctx, name):
    """Set her rig in one of the working poses, for a picture."""
    rig = Rig.of(ctx.arm).read(ctx.arm)
    moves, now = poses(rig)[name], {}
    if ctx.arm.animation_data:
        ctx.arm.animation_data.action = None
    for bone in ctx.arm.data.bones:                         # parents come first
        own = np.array(bone.matrix_local)
        now[bone.name] = moves[rig.names.index(bone.name)] @ own
        if bone.parent:
            own, turn = np.linalg.inv(np.array(bone.parent.matrix_local)) @ own, np.linalg.inv(now[bone.parent.name]) @ now[bone.name]
        else:
            turn = now[bone.name]
        ctx.arm.pose.bones[bone.name].matrix_basis = Matrix(np.linalg.inv(own) @ turn)
    bpy.context.view_layer.update()


def bare(body):
    """Which triangles are bare skin, and which costume."""
    mesh = body.data
    slot, uv = np.empty(len(mesh.polygons), 'i'), np.empty(2*len(mesh.loops), 'f')
    mesh.attributes['source_slot'].data.foreach_get('value', slot)
    mesh.uv_layers['UVMap'].uv.foreach_get('vector', uv)
    image = next(i for i in bpy.data.images if i.name.split('.')[0] == 'T_HuaYan_Body_MSK')
    red = np.empty(len(image.pixels), 'f')
    image.pixels.foreach_get(red)
    w, h = image.size
    red, uv = red.reshape(h, w, -1)[..., 0], uv.reshape(-1, 3, 2)
    spots = np.concatenate((uv.mean(1, keepdims=True), .6*uv + .4*uv.mean(1, keepdims=True)), 1)
    tone = red[(spots[..., 1]*h).astype(int).clip(0, h - 1), (spots[..., 0]*w).astype(int).clip(0, w - 1)].mean(1)
    skin = np.isin(slot, (hc.SKIN, hc.FACE)) & (tone > .5)
    return skin, ~skin & ~np.isin(slot, (hc.HAIR, hc.CARDS))


def dump(ctx):
    """Her body, its weights and the working poses for hero_ease.py. hero_build.py calls it while the weights are the pinned ones."""
    rig = Rig.of(ctx.arm).read(ctx.arm)
    body = skins.gather(ctx, rig.names, ('Body',))[0]
    skin, costume = bare(body.obj)
    moves = poses(rig)
    np.savez(hc.POSES, v=body.v, tri=body.tri, ids=body.ids, w=body.w, names=np.array(rig.names), skin=skin, costume=costume,
             poses=np.array(list(moves)), m=np.stack(list(moves.values())))


def where(body, names, torn, area):
    """The joints that move the stretched faces most, with their share of the stretched surface, and its middle."""
    joint = body.ids[body.tri[torn], 0]
    size = np.bincount(joint.ravel(), np.repeat(area[torn], 3)/3., len(names))
    most = np.argsort(-size)[:4]
    middle = (body.v[body.tri[torn]].mean(1)*area[torn, None]).sum(0)/area[torn].sum()
    return dict(joints={names[k]: f'{100.*size[k]/size.sum():.0f}%' for k in most if size[k] > 0.}, middle_m=np.round(middle, 3).tolist())


def native(ctx):
    rig = Rig.of(ctx.arm).read(ctx.arm)
    parts = skins.gather(ctx, rig.names, ('Body', 'Hair', 'Strands', 'Eyes', 'Mouth', 'Lashes'))
    body, moves = parts[0], poses(rig)
    used = {rig.names[j] for p in parts for j in np.unique(p.ids[p.w > 0.])}
    strain = skins.Strain(body)
    skin, costume = bare(body.obj)
    out = dict(sole_error_mm=[round(1000.*abs(float(body.v[body.v[:, 0]*s > 0., 2].min())), 4) for s in SIDES.values()],
               opposite_leg=round(skins.opposite_leg(rig, body), 4),
               twists_without_skin=sorted(n for n in rig.names if '_twist_' in n and n not in used),
               surface_m2=dict(skin=round(float(strain.area[skin].sum()), 4), costume=round(float(strain.area[costume].sum()), 4)), poses={})
    for name, m in moves.items():
        torn, row = strain.torn(body.posed(m)), {}
        for kind, own in (('skin', skin), ('costume', costume), ('other', ~skin & ~costume)):
            row[f'{kind}_percent'] = round(100.*float(strain.area[torn & own].sum()/strain.area[own].sum()), 3)
            if (torn & own).any():
                row[f'{kind}_at'] = where(body, rig.names, torn & own, strain.area)
        out['poses'][name] = row
        print('POSE', name, row, flush=True)
    return out
