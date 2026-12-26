"""Keep neck and overlapping collar UV seams intact during LOD0 reduction."""
import numpy as np


def seam_ring(region, triangles, uv):
    """Find split UVs on shared vertices and keep both faces of every seam."""
    nearby = region[triangles].any(axis=1)
    tri = triangles[nearby]
    corners = tri.ravel()
    chart = uv[nearby].reshape(-1, 2)
    # Comparing each loop to one representative also catches three-way joins.
    representative = np.empty((len(region), 2), dtype=chart.dtype)
    representative[corners] = chart
    split = np.any(abs(chart - representative[corners]) > 1.e-6, axis=1)
    seam = np.zeros_like(region)
    seam[corners[split]] = True
    seam &= region
    return np.unique(tri[seam[tri].any(axis=1)])


def protect(group, f, x, y, z):
    """Pin a narrow band on the front of the neck, in fitted height units."""
    mesh = group.id_data.data
    u, depth, level = f.nose
    region = ((abs(x - u) < .063) & (y > depth - .035) & (y < depth + .105)
              & (z > level - .156) & (z < level - .022))
    loops = np.empty(len(mesh.loops), dtype='i')
    mesh.loops.foreach_get('vertex_index', loops)
    uv = np.empty((len(loops), 2), dtype='f')
    mesh.uv_layers.active.uv.foreach_get('vector', uv.ravel())
    keep = seam_ring(region, loops.reshape(-1, 3), uv.reshape(-1, 3, 2))
    if keep.size:
        group.add(keep.tolist(), 0., 'REPLACE')
    return len(keep)
