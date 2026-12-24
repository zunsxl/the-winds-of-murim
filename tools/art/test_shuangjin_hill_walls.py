"""Street-level checks on the issued D5 and D6 house walls, in centimetres."""
import unittest

import numpy as np

from test_shuangjin_sites import catalog, mesh, sj


def exposed_faces(triangles, axis, sign, limit, across, heights):
    """Find the first face and any coincident skin on each horizontal ray.

    Project onto the wall. Two triangles can meet on an edge without
    fighting over any area, so only count *interior* hits for duplicates.
    Return triangle indices into the original export. Measure the depth
    from the lot line, positive towards the room.
    """
    a, b, c = triangles.transpose(1, 0, 2)
    front = sign*np.cross(b-a, c-a)[:, axis] > 1e-6
    depth = limit-sign*triangles[:, :, axis]
    candidates = np.flatnonzero(front & (depth.min(axis=1) <= 6.1))
    wall = triangles[candidates][:, :, [1-axis, 2, axis]].copy()
    wall[:, :, 2] = depth[candidates]
    bottom, top = wall[:, :, 1].min(axis=1), wall[:, :, 1].max(axis=1)
    for z in heights:
        row = np.flatnonzero((bottom <= z) & (top >= z))
        if not len(row):
            raise AssertionError(f'No wall at z={z:.2f}')
        p, q, r = wall[row].transpose(1, 0, 2)
        u, v = q-p, r-p
        det = u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]
        dx, dz = across[:, None]-p[:, 0], z-p[:, 1]
        i = (dx*v[:, 1]-dz*v[:, 0])/det
        j = (dz*u[:, 0]-dx*u[:, 1])/det
        margin = np.minimum(np.minimum(i, j), 1-i-j)
        distance = np.where(margin >= -1e-7, p[:, 2]+i*u[:, 2]+j*v[:, 2], np.inf)
        first = distance.min(axis=1)
        if np.any(first > 6.1):
            x = across[np.argmax(first)]
            raise AssertionError(f'Gap in cladding at {x:.2f}, z={z:.2f}')
        same = (distance <= first[:, None]+.001) & (margin > 1e-6)
        if np.any(same.sum(axis=1) > 1):
            x = across[same.sum(axis=1).argmax()]
            raise AssertionError(f'Duplicate wall skin at {x:.2f}, z={z:.2f}')
        yield candidates[row[distance.argmin(axis=1)]]


class TestShuangjinHillWalls(unittest.TestCase):
    def test_stone_courses_and_party_walls(self):
        for district in (5, 6):
            for number in range(1, 11):
                key = f'SM_Kit_D{district}_{number:02}'
                row = catalog()[key]
                half = row['boundsCm'][3]-sj.kit_side_reach(key, row['typology'])
                depth = -row['sockets']['Door_01'][1]
                party = row['typology'] == 'PartyShophouse'
                fbx = mesh(key)
                verts = np.asarray(fbx.render_verts_m)*100
                faces = verts[np.asarray(fbx.render_polys)]
                slots = np.asarray(fbx.material_names)[fbx.poly_material_indices]
                if party:
                    with self.subTest(key=key, boundary='render and collision'):
                        self.assertLessEqual(np.abs(verts[:, 0]).max(), half+.01)
                        pan = verts[np.isclose(verts[:, 2], -27, atol=.01)]
                        self.assertGreaterEqual(np.ptp(pan[:, 0]), 2*half-10)
                        for hull, (points, _) in fbx.collision_hulls.items():
                            self.assertLessEqual(np.abs(np.asarray(points)[:, 0]).max()*100,
                                                 half+.01, hull)
                for axis, sign in ((0, -1), (0, 1), (1, 1)):
                    with self.subTest(key=key, axis=axis, sign=sign):
                        full = party and axis == 0
                        limit, span = (depth, half) if axis else (half, depth)
                        # Party walls end in bevels. On the rear face,
                        # stay clear of their narrow return at both ends.
                        inset = 6.7 if party and not full else .73
                        across = np.arange(-span+inset, span-inset, 8.37)
                        heights = [1.37, 7.16, 11.81, 16.31, 19.67]
                        if full:
                            heights.extend(np.arange(23.13, 750, 8.91))
                        rays = exposed_faces(faces, axis, sign, limit, across, heights)
                        materials = slots[np.stack(list(rays))]
                        if full:
                            # Keep the floor ledge inside the room and seat
                            # the rebate posts against the thicker courses.
                            ys = np.arange(-span+31.65, span-31, 5.137)
                            levels = (1.31, 11.6, 12.27, 40.3, 45.6, 316.7, 338.4, 359.65)
                            lining = faces[(sign*faces[:, :, axis]).min(axis=1) > limit-28]
                            inside = exposed_faces(lining, axis, -sign, 20-limit, ys, levels)
                            for height, indices in zip(levels, inside, strict=True):
                                if height < 12:
                                    hit = limit-sign*lining[indices, :, axis]
                                    np.testing.assert_allclose(hit, 23.5, atol=.01)
                            z = np.asarray(heights)
                            self.assertTrue(np.any(materials[z < 15] == 'StoneWrap'))
                            for sill, head in ((62, 316), (387, 676)):
                                panel = materials[(z > sill) & (z < head)]
                                self.assertTrue(np.any(panel == 'TimberWrap'))
                                self.assertTrue(np.any(panel == 'PlasterWrap'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
