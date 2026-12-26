"""Test the relaxed hands against worn equipment, clothing and each other."""
import numpy as np
from mathutils.bvhtree import BVHTree
import bpy
from survey import positions
from figure import fraction


def surface(obj):
    current = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = current.data
    v = positions(mesh)
    tri = np.empty((len(mesh.loop_triangles), 3), dtype='i')
    mesh.loop_triangles.foreach_get('vertices', tri.ravel())
    return v, tri


def tree(v, tri):
    index, faces = np.unique(tri.ravel(), return_inverse=True)
    return BVHTree.FromPolygons(v[index].tolist(), faces.reshape(-1, 3).tolist(), all_triangles=True)


def hand_masks(body, tri, f):
    v = positions(body.data) / f.p.height
    x, y, z = v.T
    for sign in (1, -1):
        sh, el, wr, tip = f.arms[sign]
        distal = (sign * (x - wr[0]) > -.026) & (fraction(v, wr, tip) > -.02)
        if f.p.i in (12, 22):
            distal &= z > .658
        own_arm = sign * (x - sh[0]) > .064
        opposite_hand = -sign * x > .273
        yield distal[tri].any(axis=1), (~(own_arm | opposite_hand))[tri].all(axis=1)


def contacts(figure, body, equipment):
    v, tri = surface(body)
    gear = tree(*surface(equipment))
    hands, count = [], []
    for palm, coat in hand_masks(body, tri, figure):
        test = tree(v, tri[palm])
        hips = tree(v, tri[coat])
        hands.append(test)
        count.extend([len(test.overlap(hips)), len(test.overlap(gear))])
    return count + [len(hands[0].overlap(hands[1]))]


def self_contacts(f, body, rest, tri, v):
    """Non-neighbouring triangles crossing inside either hand or cuff."""
    counts = []
    for side in (1,-1):
        wr, tip = f.arms[side][-2:]
        region = ((fraction(rest,wr,tip)>.039) & (side*(rest[:,0]-wr[0])>-.04) &
                  (np.linalg.norm(rest-wr, axis=1)<.14))
        if f.p.i in (12,22):
            region &= rest[:,2] > .628
        faces = tri[region[tri].all(axis=1)]
        hand = tree(v, faces)
        count = sum(i < j and not set(faces[i]).intersection(faces[j])
                    for i,j in hand.overlap(hand))
        counts.append(count)
    return counts


def grip_test(f, arm, body):
    """Check the free fingers at rest, in the saved pose and partway through a grip."""
    from math import radians
    from mathutils import Quaternion, Vector
    from build import rotate
    from figure import suffix
    arm.data.pose_position = 'REST'
    bpy.context.view_layer.update()
    rest, tri = surface(body)
    rest /= f.p.height
    result = dict(rest=self_contacts(f,body,rest,tri,rest))
    arm.data.pose_position = 'POSE'
    bpy.context.view_layer.update()
    v, tri = surface(body)
    result['idle'] = self_contacts(f,body,rest,tri,v)
    saved = {}
    try:
        for side in (1,-1):
            wr, tip = map(Vector, f.arms[side][-2:])
            dorsal = Vector((0., -1., 0.)).cross(tip-wr).normalized()*side
            axis = (tip-wr).cross(-dorsal).normalized()
            for finger,w in [('index',.81),('middle',.925),('ring',1.),('pinky',1.05)]:
                for n,a in enumerate((28.,43.,19.),1):
                    joint = f'{finger}_0{n}' + suffix(side)
                    saved[joint] = arm.pose.bones[joint].matrix_basis.copy()
                    rotate(arm,joint,Quaternion(axis,radians(a*w)))
        bpy.context.view_layer.update()
        v, tri = surface(body)
        result['flexed'] = self_contacts(f,body,rest,tri,v)
    finally:
        for key,matrix in saved.items():
            arm.pose.bones[key].matrix_basis = matrix
        bpy.context.view_layer.update()
    return result
