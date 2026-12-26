"""Restore centimetre FBX inverse binds to the precision of its float64 tables."""
import re
import struct

import numpy as np


def refine(path, parts):
    # Each exported object is bound at the origin with an identity local matrix.
    # The Blender exporter evaluates inverse binds in float32. In centimetres
    # the accumulated round-off can trigger the FBX SDK's pose reconstruction.
    # Only replace the 16 uncompressed doubles, retaining all FBX table offsets.
    raw = bytearray(path.read_bytes())
    matrices = []
    for label in (b'Transform', b'TransformLink', b'TransformAssociateModel', b'Matrix'):
        key = bytes([len(label)]) + label + b'd' + struct.pack('<III', 16, 0, 128)
        positions = [m.end() for m in re.finditer(re.escape(key), raw)]
        if len(positions) != parts * (91 if label == b'Matrix' else 89):
            raise ValueError(f'Unexpected {label} array count for {path.stem}')
        matrices.append(positions)
    pose = matrices.pop()
    values = np.array(matrices).T
    if not (values[:, 0] < values[:, 1]).all() or not (values[:, 1] < values[:, 2]).all():
        raise ValueError('Unexpected order of FBX cluster matrices')
    def read(where):
        return np.array([np.frombuffer(raw, '<f8', 16, offset=i).reshape(4, 4).T for i in where])
    old, joint, model = map(read, matrices)
    if np.max(np.abs(joint @ old - model)) > .0002:
        raise ValueError('Non-identity mesh space requires an explicit mesh bind matrix')
    # The FBX SDK decomposes each bind matrix into rotation and scale. Remove
    # minute shear in the Blender axes and write the same orthogonal basis to
    # every copy of the joint pose, before computing its inverse in float64.
    poses = np.array(pose).reshape(parts, 91)[:, 2:].ravel()
    if not np.allclose(joint, read(poses), atol=1e-8):
        raise ValueError('Pose array order differs from the cluster order')
    a, scale, b = np.linalg.svd(joint[:, :3, :3])
    if np.max(np.abs(scale - 1.)) > .0005:
        raise ValueError('Unexpected bone scale')
    joint[:, :3, :3] = a @ b
    for dest, mirror, matrix in zip(poses, matrices[1], joint):
        raw[dest:dest + 128] = raw[mirror:mirror + 128] = matrix.T.astype('<f8').tobytes()
    exact = np.linalg.solve(joint, model)
    if not np.all(np.isfinite(exact)) or np.max(np.abs(old - exact)) > .048:
        raise ValueError('Unexpected FBX bind deviation')
    for position, matrix in zip(matrices[0], exact):
        raw[position:position + 128] = matrix.T.astype('<f8').tobytes()
    path.write_bytes(raw)
