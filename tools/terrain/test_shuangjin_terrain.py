"""T-TOOL-07: independently sample the staged Landscape, flow and dry-mask contracts."""
import itertools
import json
import unittest

import numpy as np
from PIL import Image
from scipy.ndimage import label, map_coordinates

from tools.terrain import generate_shuangjin_terrain as terrain
from tools.art import lint_art


class ShuangjinTerrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.controls, cls.districts, cls.city = terrain.load_inputs()
        cls.maps = {}
        for fp in terrain.OUTPUT.glob('T_Shuangjin_*.png'):
            with Image.open(fp) as image:
                cls.maps[fp.stem.removeprefix('T_Shuangjin_')] = np.array(image)
        cls.z = (cls.maps['H16'].astype(float) - 32768) / 128

    def test_repeatable_bake(self):
        rebuilt = terrain.generate(self.cfg, self.controls, self.districts, self.city)
        self.assertEqual(len(rebuilt), 12)
        self.assertEqual(self.maps.keys(), rebuilt.keys())
        for name, pixels in rebuilt.items():
            with self.subTest(name=name):
                np.testing.assert_array_equal(self.maps[name], pixels, strict=True)

    def test_landscape_profile_and_seating(self):
        self.assertEqual(self.maps['H16'].dtype, np.uint16)
        self.assertEqual(self.z.shape, (1009, 1009))
        self.assertLess(self.z[:, 0].max(), -8)
        self.assertGreater(self.z[:, -1].min(), 26)
        # The inland climb from timber through market and tea street to the two residential benches.
        profile = self.z[504, np.array([-200, -150, -55, 32, 109, 170, 212, 232, 380]) + 504]
        self.assertTrue((np.diff(profile) > 0).all(), profile)
        for b in self.city['buildings']:
            box = b['shelterBox']
            xs, ys = [slice(int(np.floor(box['min' + k + 'Cm'] / 100)) + 504,
                            int(np.ceil(box['max' + k + 'Cm'] / 100)) + 505) for k in 'XY']
            with self.subTest(building=b['id']):
                np.testing.assert_allclose(self.z[ys, xs], box['floorZCm'] / 100 - 0.02, atol=0.004)
        for b in self.city['openAirStructures']:
            if b['kind'] == 'Pier':
                x, y, _ = b['centerCm']
                self.assertTrue(-3.5 < self.z[504 + y // 100, 504 + x // 100] < -1.6)

    def test_navigable_troughs_and_directed_current(self):
        self.assertEqual(label(self.z < 0)[1], 1)
        flow = self.maps['WaterFlowMap']
        self.assertEqual(flow.shape, (1024, 1024, 3))
        self.assertEqual(flow.dtype, np.uint8)
        self.assertTrue(np.all(flow[:, 0, 1] > 128))
        self.assertTrue(np.all(flow[:, 0, 2] > 0))
        for name, canal in self.cfg['canals'].items():
            self.assertGreaterEqual(len(canal['pointsM']), 2)
            for a, b in itertools.pairwise(canal['pointsM']):
                with self.subTest(canal=name, start=a):
                    tangent = np.subtract(b, a)
                    length = np.linalg.norm(tangent)
                    centers = np.linspace(a, b, int(4 * length) + 1)
                    # Sample a swath, not just the control points. Bilinear sampling
                    # catches a single dry vertex or plug between stations.
                    normal = np.array([-tangent[1], tangent[0]]) / length
                    for offset in range(-3, 4):
                        coords = (centers + offset * normal + 504).T[::-1]
                        self.assertLess(map_coordinates(self.z, coords, order=1).max(), -1.6)
                    cols, rows = ((centers + 504) * 1024 / 1008).astype(int).T
                    values = flow[rows, cols]
                    self.assertGreater(values[:, 2].min(), 0)
                    self.assertGreater(np.dot(values[len(values) // 2, :2] - 127.5, tangent), 0)

    def test_six_normalized_districts_and_weather_inputs(self):
        total = np.zeros_like(self.z, dtype=np.uint16)
        for i, name in enumerate(terrain.LAYERS):
            mask = self.maps['Mask_' + name]
            self.assertEqual(mask.shape, self.z.shape)
            self.assertEqual(mask.dtype, np.uint8)
            total += mask
            d = self.districts[i]
            x, y = (int(v / 100) + 504 for v in d['centroidCm'])
            self.assertEqual(mask[y, x], 255)
            self.assertTrue(((mask > 0) & (mask < 255)).any())
        self.assertTrue((total == 255).all())
        for name in ('Flow', 'Cavity', 'Puddle'):
            mask = self.maps['Mask_' + name]
            self.assertEqual(mask.shape, self.z.shape)
            self.assertEqual(mask.dtype, np.uint8)
            self.assertGreater(np.ptp(mask), 0)
        self.assertFalse(self.maps['Mask_Puddle'][self.z < 0].any())

    def test_closed_roof_boxes_and_deck_exposure(self):
        dry = self.maps['Mask_InteriorDry']
        self.assertEqual(dry.shape, (2048, 2048, 4))
        self.assertEqual(dry.dtype, np.uint8)
        self.assertEqual(dry.nbytes, 16 * 1024**2)
        decoded = (dry[..., 1].astype(float) * 256 + dry[..., 2]) * 6000 / 65535
        covered = np.zeros(decoded.shape, dtype=bool)
        self.assertEqual(len(self.city['buildings']), 45)
        self.assertEqual(len(self.cfg['roofFootprints']), 45)
        for b, mirror in zip(self.city['buildings'], self.cfg['roofFootprints'], strict=True):
            with self.subTest(building=b['id']):
                self.assertEqual(mirror, {k: b[k] for k in ('id', 'districtId', 'shelterBox')})
                box = b['shelterBox']
                # UE nearest sampling at both bounds; maximum is inclusive, even at a texel boundary.
                u = [(box[k] + 26400) * 2048 // 51200 for k in ('minXCm', 'maxXCm')]
                v = [(box[k] + 28800) * 2048 // 57600 for k in ('minYCm', 'maxYCm')]
                sl = np.s_[v[0]:v[1] + 1, u[0]:u[1] + 1]
                self.assertFalse(covered[sl].any())
                covered[sl] = True
                self.assertLess(np.abs(decoded[sl] - box['roofZCm']).max(), 0.1)
                self.assertTrue((decoded[sl] - 20 > box['floorZCm']).all())
                self.assertGreater(np.ptp(dry[sl][..., 3]), 0)
                if b['id'] == 'LM_HarborShrineSignalTower':
                    self.assertLess(decoded[sl].max() - 20, 4400)
        np.testing.assert_array_equal(dry[..., 0], covered * 255)
        self.assertFalse(decoded[~covered].any())
        self.assertEqual(label(covered)[1], 45)


class ShuangjinLint(unittest.TestCase):
    """Exercise LINT-ART-02..06 and LINT-ART-11 before downstream FBXs are available."""

    def test_lattice_transmission_is_not_cutout_coverage(self):
        screen = np.full((16, 16, 4), 128, dtype=np.uint8)
        screen[:8, :, :] = 0
        errors, _ = lint_art.check_dielectric_albedo_array(screen, 'screen', seamless_wrap=False,
                                                          translucency_in_alpha=True)
        self.assertTrue(any('p05' in err for err in errors))

    def test_trim_seam_only_wraps_horizontally(self):
        band = np.zeros((256, 256, 3), dtype=np.uint8)
        band[:128] = 255
        self.assertFalse(lint_art.check_seamless_tile_quality(band, 'trim', seamless_4way=False)[0])
        band[:, -1] = 50
        self.assertTrue(lint_art.check_seamless_tile_quality(band, 'trim', seamless_4way=False)[0])

    def test_alpha_contracts_and_urban_band(self):
        spec = terrain.ROOT / 'docs/specs/v0.2.0-technical-spec.md'
        assets, _, _ = lint_art.load_effective_contract(terrain.ROOT, spec)
        city = [d for d in assets if '/Shuangjin/' in d.rel_path]
        self.assertEqual(sum(map(lint_art.is_height_alpha_albedo, city)), 10)
        self.assertEqual([d.filename for d in city if lint_art.is_translucency_alpha_albedo(d)], ['T_Arch_LatticeScreen_D.png'])
        self.assertEqual(len(lint_art.METAL_SHEETS), 6)
        ext = lint_art.FbxExtendedInfo(render_verts_m=[(0, 0, 0), (1, 0, 0), (0, 1, 0)], render_polys=[(0, 1, 2)],
                                        uv0_per_corner=[(0, 0), (0.1, 0), (0, 0.1)], material_names=['TimberWrap'])
        self.assertTrue(lint_art.validate_fbx_slot_uvs(ext, 'Shuangjin/Kits/Shell.fbx'))
        self.assertFalse(lint_art.validate_fbx_slot_uvs(ext, 'Shuangjin/Terrain/Ring.fbx'))

    def test_hull_run_requires_closed_consecutive_matching_hulls(self):
        tetra = ([(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1)], [(0, 1, 2), (0, 3, 1), (1, 3, 2), (2, 3, 0)])
        row = '| `SM_Test.fbx` | `UCX_SM_Test_01..NN` |'
        required = lint_art.parse_expected_collisions(row)['SM_Test.fbx']
        hulls = {'UCX_SM_Test_01': tetra, 'UCX_SM_Test_02': tetra}
        self.assertFalse(lint_art.collision_errors('test', required, hulls))
        for name in ('UCX_SM_Test_04', 'UBX_SM_Test_03', 'UCX_SM_Test_03_copy'):
            self.assertTrue(lint_art.collision_errors('test', required, {**hulls, name: tetra}))
        self.assertTrue(lint_art.collision_errors('test', required, {'UCX_SM_Test_01': (tetra[0], tetra[1][:-1])}))

    def test_rail_and_hinges(self):
        doors = json.loads((terrain.ROOT / 'Content/Data/ShuangjinDoors.json').read_text())
        for variant, width in [('SingleHinged', 1.7), ('DoubleHinged', 1.2), ('CourtyardGate', 1.4), ('SlidingLattice', 1.75)]:
            rule = doors['variants'][variant]
            start = -width / 2 if variant == 'SlidingLattice' else 0
            verts = [(start, -0.06, 0), (start + width, 0.06, rule['clearHeightCm'] / 100)]
            ext = lint_art.FbxExtendedInfo(render_verts_m=verts, collision_hulls={'UBX': (verts, [])})
            self.assertFalse(lint_art.check_door_pivot(ext, variant, rule))
            ext.render_verts_m = [(x + 0.01, y, z) for x, y, z in verts]
            self.assertTrue(lint_art.check_door_pivot(ext, variant, rule))

    def test_stair_width_and_archway(self):
        def box(x, y, z):
            return list(itertools.product(x, y, z)), []

        ext = lint_art.FbxExtendedInfo(render_verts_m=[(0, 0, 0)])
        for width in (1.9, 2.0):
            ext.collision_hulls = {str(i): box([i * 0.3, (i + 1) * 0.3], [0, width], [0, 0.16 * (i + 1)])
                                   for i in range(4)}
            errors = lint_art.check_building_clearance(ext, 'SM_Kit_D6_ShrineTerraceWall_01')
            self.assertEqual(bool(errors), width < 2)
        for height in (2.44, 2.45):
            ext.collision_hulls = {'left': box([-6, -1], [0, 0.2], [0, 4]), 'right': box([1, 6], [0, 0.2], [0, 4]),
                                   'lintel': box([-1, 1], [0, 0.2], [height, 4])}
            errors = lint_art.check_building_clearance(ext, 'SM_Kit_D5_TerraceAlleyWall_01')
            self.assertEqual(bool(errors), height < 2.45)

    def test_clearance_requires_open_door_and_interior_headroom(self):
        def probe(gap, ceiling):
            ext = lint_art.FbxExtendedInfo(render_verts_m=[(0, 0, 0)])
            walls = [(-3, -3, 3, -2.9), (-3, -3, -2.9, 3), (2.9, -3, 3, 3),
                     (-3, 2.9, -gap / 2, 3), (gap / 2, 2.9, 3, 3)]
            for i, (x, y, u, v) in enumerate(walls):
                ext.collision_hulls[str(i)] = (list(itertools.product([x, u], [y, v], [0, 4])), [])
            ext.collision_hulls['ceiling'] = (list(itertools.product([-3, 3], [-3, 3], [ceiling, 4])), [])
            return lint_art.check_building_clearance(ext, 'SM_Kit_D1_WharfHouse_01')
        self.assertFalse(probe(1.6, 3.2))
        self.assertTrue(probe(1.59, 3.2))
        self.assertTrue(probe(1.6, 3.19))


if __name__ == '__main__':
    unittest.main()
