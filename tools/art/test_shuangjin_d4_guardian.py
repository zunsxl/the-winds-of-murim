"""Reload the carved hall guardian, from its foot to the upper return."""
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools" / d) for d in ("art", "dcc", "ue_import")]
import shuangjin_common as sj
from lint_art import check_connective, validate_fbx_slot_uvs
from regions.shuangjin.d4 import subzone_c as zone
from test_shuangjin_d5_a import _bvh_tris_intersect
from test_shuangjin_sites import closed_shell, component_ids, mesh, placements, world


class MartialGuardian(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stem = zone.GUARDIAN
        cls.row = sj.load_catalog()[cls.stem]
        cls.model = mesh(cls.stem)
        cls.vertices = np.asarray(cls.model.render_verts_m)*100
        cls.faces = np.asarray(cls.model.render_polys)
        cls.triangles = cls.vertices[cls.faces]
        cls.groups = component_ids(cls.model)
        cls.pose = placements(4)["CONN_D4_052"]

    def test_single_consumer_and_unchanged_collision(self):
        self.assertIn(self.stem, zone.OWNED_CONNECTIVES)
        uses = [key for d in range(1, 7) for key, p in placements(d).items() if p["variant"] == self.stem]
        self.assertEqual(uses, ["CONN_D4_052"])
        self.assertEqual(self.pose["supportId"], "Street_D4")
        self.assertEqual(self.pose["locationCm"], [9750, 8850, 822])
        self.assertEqual(self.pose["yawDeg"] % 360, 180)
        self.assertEqual(self.model.unit_scale_factor, 1)
        self.assertEqual(check_connective(self.model, self.row, sj.load_layout()), [])
        self.assertEqual(self.model.sockets_cm, {f"SOCKET_{self.stem}_Foot": (0, 0, 0)})
        np.testing.assert_allclose(np.r_[self.vertices.min(0), self.vertices.max(0)],
                                   self.row["boundsCm"], atol=.25)
        boxes = self.model.collision_hulls
        self.assertEqual(len(boxes), 2)
        for i, (lo, hi) in enumerate((((-50, -72.5, 0), (50, 72.5, 26)),
                                      ((-34, -52.2, 7.425), (34, 52.2, 147.675))), 1):
            corners, _ = boxes[f"UBX_{self.stem}_{i:02}"]
            actual = np.array(sorted(corners))*100
            expected = np.array(np.meshgrid(*zip(lo, hi))).reshape(3, -1).T
            np.testing.assert_allclose(actual, sorted(map(tuple, expected)), atol=.001)

    def test_carving_stays_inside_the_stepped_recess(self):
        # The projecting return coping starts 23 cm below the landing.
        # Include whole triangles spanning a change in the depth of the niche.
        tri = world(self.triangles, self.pose)
        lo, hi = tri.min(1), tri.max(1)
        for y0, y1, x in ((8766, 8818, 9786), (8818, 8912, 9798), (8912, 8934, 9786)):
            high = (hi[:, 1] > y0) & (lo[:, 1] < y1) & (hi[:, 2] >= 927)
            self.assertFalse(np.any(hi[high, 0] > x-1))

    def test_closed_outward_cuts_and_shaded_creases(self):
        self.assertTrue(closed_shell(self.faces))
        a, b, c = self.triangles.transpose(1, 0, 2)
        normals = np.cross(b-a, c-a)
        volumes = np.bincount(self.groups, weights=(a*normals).sum(1)/6)
        self.assertGreater(volumes.min(), 0)
        lengths = np.linalg.norm(normals, axis=1)
        self.assertGreater(lengths.min(), 0)
        corners = np.asarray(self.model.normals_per_corner).reshape(-1, 3, 3)
        np.testing.assert_allclose(np.linalg.norm(corners, axis=2), 1, atol=.001)
        # A folded ribbon can be a closed solid with positive volume. Look
        # for a corner pointing back through the surface on an inside curl.
        alignment = np.einsum("ij,ikj->ik", normals/lengths[:, None], corners)
        self.assertGreater(alignment.min(), 0)
        self.assertTrue(np.any(alignment[self.triangles.min(1)[:, 2] > 90] < .99))
        self.assertTrue(np.any(alignment[self.triangles.max(1)[:, 2] < 7] > .99999))

    def test_every_detail_attached_to_foot(self):
        parts = [self.triangles[self.groups == i] for i in np.unique(self.groups)]
        lo = np.stack([p.min(axis=(0, 1)) for p in parts])
        hi = np.stack([p.max(axis=(0, 1)) for p in parts])
        seen = set(np.flatnonzero(lo[:, 2] < .01))
        self.assertEqual(len(seen), 1)
        todo = list(seen)
        while todo:
            i = todo.pop()
            overlaps = np.all((lo < hi[i]) & (hi > lo[i]), axis=1)
            for j in np.flatnonzero(overlaps):
                if j not in seen and _bvh_tris_intersect(parts[i], parts[j]):
                    seen.add(j)
                    todo.append(j)
        self.assertEqual(seen, set(range(len(parts))))

    def test_inlaid_eyes_bell_and_frieze(self):
        self.assertEqual(self.model.material_names, self.row["slots"])
        self.assertEqual(validate_fbx_slot_uvs(self.model, self.row["mesh"],
                                               texture_size_px=2048, allow_wrap_uv0=True), [])
        slots = np.asarray(self.model.poly_material_indices)
        self.assertEqual(set(slots), set(range(len(self.row["slots"]))))
        metal = self.triangles[slots == self.row["slots"].index("JoineryClamp")]
        # No large metal nose. Only the two inset pupils above the collar.
        high = metal[metal.min(1)[:, 2] > 90]
        self.assertGreater(len(high), 0)
        self.assertGreater(high[:, :, 2].min(), 127)
        self.assertLess(high[:, :, 2].max(), 135)
        self.assertTrue(np.any(metal[:, :, 2] < 72))
        uv = np.asarray(self.model.uv0_per_corner).reshape(-1, 3, 2)
        spans = np.ptp(uv, axis=1)
        carves = (self.triangles.max(1)[:, 2] < 20) & (spans[:, 0] > .6) & (spans[:, 1] > .1)
        self.assertEqual(int(carves.sum()), 2*(2+3)*2)


if __name__ == "__main__":
    unittest.main()
