"""Reduce the actual finished hair. Only thinning priorities come from the original solve."""
import numpy as np

import finish_hair


def priorities(solved, colours, roots):
    """Match the original random dye at each root. Disambiguate clipped whites by position.

    Some fitted grooms omit entire cards or shorten them after solving. Matching
    by vertex index can restore the discarded cards or move an unrelated lock.
    """
    lookup = {}
    for i, c in enumerate(np.asarray(solved['dye'], dtype='f')):
        lookup.setdefault(tuple(c), []).append(i)
    take = []
    for i, c in enumerate(np.asarray(colours, dtype='f')):
        choices = lookup.get(tuple(c))
        if not choices:
            raise ValueError('Hair solve does not match the packed groom')
        if len(choices) == 1:
            take.append(choices[0])
            continue
        # A fitted card can have moved slightly when seated against the head.
        distance = np.linalg.norm(solved['root'][choices] - roots[i], axis=1)
        first, second = np.argsort(distance)[:2]
        if distance[first] > 1. or distance[second] - distance[first] < .05:
            raise ValueError(f'Ambiguous card dye at root {i}, nearest in mm {distance[[first, second]]}')
        take.append(choices[first])
    if len(set(take)) != len(take):
        raise ValueError('Two packed cards match the same solved card')
    return {key: solved[key][take] for key in ('layer', 'rank', 'tag')}


def packed(obj, solved):
    """Keep the model's card grids, shading, UVs and fitted roots in the solver's space."""
    import core

    mesh = obj.data
    read = finish_hair._read
    first, rails, _, start, last, _ = finish_hair._rows(read(mesh.attributes['root_t'].data, 'value'))
    begin = first[start]
    points = core.vertices(obj).astype('d')
    roots = (read(mesh.attributes['root_at'].data, 'vector', 3)[begin] - solved['nose']) * 1000.
    colours = read(mesh.color_attributes['Dye'].data, 'color', 4)[begin]
    indices = read(mesh.loops, 'vertex_index', dtype='i')
    normal, uv = np.empty_like(points), np.empty((len(points), 2))
    normal[indices] = read(mesh.corner_normals, 'vector', 3)
    uv[indices] = read(mesh.uv_layers['UVMap'].uv, 'vector', 2)
    # LOD1 and LOD2 use one dye per card. The full mesh has the finer variation across each lock.
    return {**solved, **priorities(solved, colours, roots), 'size': np.column_stack((last - start + 1, rails[start])),
            'root': roots, 'p': (points - solved['nose']) * 1000.,
            'uv': uv, 'n': normal, 'dye': colours}
