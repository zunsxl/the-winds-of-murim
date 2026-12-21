"""Ground and passage checks for Shuangjin's hillside routes, in UE cm."""

import math
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_shuangjin_sites import feet, landscape, mesh, placements, sj, surface, terrain, triangles, world


def _underside(faces, points, reach):
    """Reflect Z and reverse winding to sample the lowest downward face."""
    flip = np.array([1, 1, -1])
    return -surface(faces[:, ::-1]*flip, points*flip, reach)


class _StreetRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.heights = terrain()
        cls.rows = placements(cls.district)
        cls.faces = {}
        for key in cls.anchors:
            row = cls.rows[key]
            cls.faces[key] = {}
            for kind, faces in triangles(mesh(row['variant'])):
                # Small incidental items have a render mesh and an empty
                # collision array. Keep both in the same triangle format.
                faces = world(faces.reshape(-1, 3, 3), row)
                cls.faces[key][kind] = faces[faces[:, :, 1].max(axis=1) > cls.south_limit]

    def _walk(self, start, end, low, high, *, width=200, clearance=320):
        # At most 2 cm between stations and 5 cm between parallel tracks.
        along = np.linspace(start, end, 1+math.ceil(math.dist(start, end)/2))
        across = np.linspace(-width/2, width/2, 1+2*math.ceil(width/10))
        dx, dy = np.subtract(end, start)
        normal = np.array([-dy, dx])/math.hypot(dx, dy)
        xy = (along+across[:, None, None]*normal).reshape(-1, 2)
        probes = np.c_[xy, np.full(len(xy), (high+low)/2)]
        soil = landscape(self.heights, probes)
        for kind in ('visible', 'collision'):
            with self.subTest(start=start, end=end, surface=kind):
                faces = np.vstack([parts[kind] for parts in self.faces.values()])
                floor = np.maximum(soil, surface(faces, probes, (high-low)/2))
                self.assertGreaterEqual(floor.min(), low)
                self.assertLessEqual(floor.max(), high)
                rise = np.diff(floor.reshape(2, len(across), -1), axis=2)
                self.assertLessEqual(abs(rise).max(), 18.01)
                # Check the space above each tread, from the first
                # non-step obstacle to the top of the clearance envelope.
                head = np.c_[xy, floor.max(axis=0)+(18+clearance)/2]
                reach = (clearance-18)/2-.01
                self.assertTrue(np.isinf(_underside(faces, head, reach)).all())
                self.assertTrue(np.isneginf(surface(faces, head, reach)).all())


class SouthHillsideTests(_StreetRoute):
    district = 2
    south_limit = 13500
    anchors = ('Street_D2', 'CONN_D2_069', 'CONN_D2_098')

    def test_street_and_pavilion_bearings(self):
        link = next(r for r in sj.load_layout()['Links']
                    if r['id'] == 'LNK_D2_SouthHillsideTerraceWalk')
        x, y, _ = np.array(link['pointsCm']).T
        stations = np.linspace(x[0]+18, x[-1]-18, 503)
        centre = np.interp(stations, x, y)
        shoulder = link['widthCm']/2 - 20
        probes = np.vstack([np.c_[stations, centre+d, np.zeros_like(stations)]
                            for d in (-shoulder, 0, shoulder)])
        # The outermost 72 cm of the pavilion on each side project beyond
        # the street. Verify the actual foot rim as well as the road bed.
        foot = feet(self.rows['CONN_D2_069'])
        outside = foot[abs(foot[:, 1]-14650) > 161]
        self.assertGreater(len(outside), 0)
        probes = np.vstack([probes, outside])
        soil = landscape(self.heights, probes).min(axis=0)
        for kind, faces in self.faces['Street_D2'].items():
            with self.subTest(surface=kind):
                bottom = _underside(faces, probes, 2000)
                self.assertLessEqual(float((bottom-soil).max()), 1.)
                bearing = surface(faces, outside, 1.)
                self.assertLessEqual(float(abs(bearing-outside[:, 2]).max()), 1.)

    def test_market_pavilion_and_wash_step(self):
        self._walk((2680, 13820.5), (2680, 14650.5), 390, 650)
        self._walk((1600, 14650), (3900, 14650), 570, 680)
        self._walk((2150, 13910.5), (2150, 14310.5), 410, 500)

    def test_east_end_returns_into_the_bank(self):
        self._walk((3980, 14650), (6000, 14650), 470, 695)
        self._walk((5430, 14650), (6000, 14650), 470, 695, width=260)
        # The bank rises across the stairs. Check lateral steps too,
        # including the narrow stone returns outside the walking lane.
        x, y = np.mgrid[5601:5800:2, 14491:14810:2]
        pts = np.c_[x.ravel(), y.ravel(), np.zeros(x.size)]
        soil = landscape(self.heights, pts)
        for kind, faces in self.faces['Street_D2'].items():
            with self.subTest(surface=kind):
                top = surface(faces, pts, 1000)
                self.assertTrue(np.isfinite(top).all())
                self.assertLessEqual(float((soil-top).max()), 0.)
                base = _underside(faces, pts, 1000)
                self.assertLessEqual(float((base-soil).max()), 1.)
                across = np.diff(top.reshape(x.shape), axis=1)
                self.assertLessEqual(float(abs(across).max()), 18.01)

    def test_market_aprons_survive_street_rebuild(self):
        # Ground contact alone can pass with a missing flag or an exposed
        # patch of soil. Check stone under every foot and out to the edges
        # of the full rice-measure apron beside the bollard (SCN_D2_28).
        table = feet(self.rows['STL_D2_110_Stock_Item_0'])
        corners = np.array([[x, y, 0] for x in (-218, 151) for y in (-92, 11)])
        quay = world(corners, dict(locationCm=[1378, 8014, 364], yawDeg=159))
        street = self.rows['Street_D2']
        for kind, faces in triangles(mesh(street['variant'])):
            with self.subTest(surface=kind):
                faces = world(faces, street)
                points = np.vstack([table, quay])
                flags = surface(faces, points, 1.)
                self.assertLessEqual(abs(flags-points[:, 2]).max(), 1.)
                self.assertTrue((flags[:len(table)] >= landscape(self.heights, table)).all())


class TerraceMarketTests(_StreetRoute):
    district = 2
    south_limit = 12900
    workshop = tuple('Workshop099_'+name for name in ('Ewer', 'Basin', 'Jar', 'Dish', 'Lamp'))
    anchors = ('Street_D2', 'CONN_D2_069', 'BLD_D2_054', 'BLD_D2_056',
               'BLD_D2_099', 'BLD_D2_099_Front', 'BLD_D2_052', *workshop,
               *(f'SCN_D2_44_Item_{i}' for i in range(5)),
               *(f'STL_D2_100_Item_{i}' for i in range(3)), 'STL_D2_100_Stock_Item_0',
               'STL_D2_112_Item_0', 'STL_D2_112_Item_1', 'STL_D2_112_Stock_Item_0',
               *(f'SCN_D2_56_Item_{i}' for i in range(7)),
               *(f'SCN_D2_55_Item_{i}' for i in range(7)),
               *(f'STL_D2_111_Item_{i}' for i in range(3)))

    def test_potter_turn_from_shop_to_shrine_and_ridge(self):
        shop = self.rows['BLD_D2_099']
        a, b = world([[0, -710, 0], [0, -278, 0]], shop)[:, :2]
        self._walk(a, b, 286, 332, width=160, clearance=245)
        self._walk((-2780, 13172), (-2362, 13172), 285, 337)
        self._walk((-2362, 13131.5), (-2362, 14650.5), 273, 610)
        self._walk((-2362, 13600), (-2162, 13600), 298, 345)
        self._walk((-2362, 13860), (-1986, 13860), 300, 385)
        self._walk((-1986, 13860), (-1986, 14256), 325, 390)
        # The upper street bends west of the workshop. Follow its bend
        # all the way to the garden and east to the tea steps.
        self._walk((-6550, 14575), (-3600, 14650), 530, 640)
        self._walk((-3600, 14650), (1100, 14650), 530, 640)

    def test_pottery_bench_and_offering_lamp(self):
        for name in self.workshop:
            item = self.rows[name]
            self.assertEqual(item['supportId'], 'Street_D2')
            self.assertEqual(item['ownerId'], 'BLD_D2_099')
            hanging = name == 'Workshop099_Lamp'
            if hanging:
                vertices = self.faces[name]['visible'].reshape(-1, 3)
                points = vertices[vertices[:, 2] > vertices[:, 2].max()-.15]
            else:
                points = feet(item)
            self.assertGreater(len(points), 0)
            for kind, street in self.faces['Street_D2'].items():
                with self.subTest(surface=kind, item=name):
                    bearing = (_underside if hanging else surface)(street, points, 5)
                    self.assertLessEqual(abs(bearing-points[:, 2]).max(), 1.)

    def test_ridge_to_tea_landing_booth_and_wash_step(self):
        self._walk((-430, 14650), (2870, 14650), 540, 650)
        self._walk((1100, 14125.5), (1100, 14650.5), 440, 640)
        self._walk((597, 14125), (2160, 14125), 355, 498, width=220)
        self._walk((597, 13870), (597, 14198), 345, 422, width=220)
        self._walk((1549, 14125), (1549, 14260), 425, 498)
        self._walk((2150, 14125), (2150, 14310), 426, 498)

    def test_pavilion_to_ginger_cart_and_return_stair(self):
        self._walk((2380, 13520), (2720, 13520), 380, 445)
        self._walk((2380, 13520), (2380, 13996), 380, 465)
        self._walk((2380, 13996), (3200, 13996), 393, 470, width=220)
        self._walk((3200, 13996), (3200, 14071), 393, 470, width=220)
        self._walk((3080, 14071), (3960, 14071), 393, 512, width=220)
        self._walk((3080, 13995), (3080, 14247), 393, 478, width=220)
        self._walk((3630, 14071), (3630, 14187), 419, 478, width=220)
        self._walk((3960, 13748), (3960, 14077), 390, 507, width=220)
        self._walk((3960, 14071.5), (3960, 14650.5), 415, 655, width=220)
        self._walk((2620, 14650), (4770, 14650), 580, 680)

    def test_ginger_cart_and_low_stock_stone(self):
        # A level slab across the cart and its front would bury the
        # basket. Test the whole rim against its own lower stone.
        cart = feet(self.rows['STL_D2_112_Item_0'])
        stock = feet(self.rows['STL_D2_112_Stock_Item_0'])
        self.assertAlmostEqual(cart[:, 2].min() - stock[:, 2].min(), 18.)
        points = np.vstack((cart, stock))
        for kind, street in self.faces['Street_D2'].items():
            with self.subTest(surface=kind):
                z = surface(street, points, 25)
                self.assertLessEqual(abs(z-points[:, 2]).max(), 1.)
                self.assertTrue((z >= landscape(self.heights, points)).all())

    def test_visitors_stand_on_the_landings_and_face_the_goods(self):
        for table, key in (('Scenes', 'SCN_D2_44'), ('Scenes', 'SCN_D2_55'),
                           ('Scenes', 'SCN_D2_56'), ('Stalls', 'STL_D2_100'),
                           ('Stalls', 'STL_D2_111'), ('Stalls', 'STL_D2_112')):
            path = sj.ROOT/f'Staging/City/Scenes/{table}.json'
            row = next(r for r in sj.read_table(path) if r['id'] == key)
            foot = np.array(row['approachCm'])
            np.testing.assert_array_equal(row['viewCm'], foot+[0, 0, 170])
            if key == 'STL_D2_100':
                self.assertGreater(foot[1], row['targetCm'][1])
            else:
                self.assertLess(foot[1], row['targetCm'][1])
            for kind, street in self.faces['Street_D2'].items():
                with self.subTest(pitch=key, surface=kind):
                    bearing = surface(street, foot[None], 220)
                    self.assertLessEqual(abs(bearing[0]-foot[2]), 1.)
                    faces = np.vstack([parts[kind] for parts in self.faces.values()])
                    # Use the ray as the vertical axis to test both the
                    # stored eye and the close-range assembly eye. Avoid
                    # counting a touch at the target itself as a blocker.
                    for height in (170, 172):
                        eye = foot+[0, 0, height]
                        axis = eye-row['targetCm']
                        length = np.linalg.norm(axis)
                        axis = axis/length
                        right = np.cross([0, 0, 1], axis)
                        right /= np.linalg.norm(right)
                        basis = np.stack((right, np.cross(axis, right), axis), axis=1)
                        view = (faces-eye) @ basis
                        mid = np.array([[0., 0., -length/2]])
                        self.assertTrue(np.isneginf(surface(view, mid, length/2-.01)).all())
                        self.assertTrue(np.isposinf(_underside(view, mid, length/2-.01)).all())


class WestGardenTests(_StreetRoute):
    district = 2
    south_limit = 12500
    garden = ('WestGarden_CamelliaEast', 'WestGarden_CamelliaFront',
              'WestGarden_CamelliaInner', 'WestGarden_BambooBroom',
              'WestGarden_HillCamellia', 'WestGarden_HillTrough')
    anchors = ('Street_D2', 'CONN_D2_070', *garden)

    def test_moon_gate_and_both_garden_beds(self):
        gate = self.rows['CONN_D2_070']
        self.assertEqual(gate['locationCm'], [-7150, 14550, 560])
        for name in self.garden:
            self.assertEqual(self.rows[name]['ownerId'], gate['id'])
            self.assertEqual(self.rows[name]['supportId'], 'Street_D2')
        points = np.vstack([feet(self.rows[name]) for name in self.anchors[1:]])
        for kind, faces in self.faces['Street_D2'].items():
            with self.subTest(surface=kind):
                bed = surface(faces, points, 97)
                self.assertLessEqual(abs(bed-points[:, 2]).max(), 1.)
                self.assertTrue((bed >= landscape(self.heights, points)).all())
                # Reach both diagonals beneath the outer pier, stair and
                # rear turn. A thin platform can pass the top check alone.
                samples = []
                for x0, y0, x1, y1 in ((-7524, 14406, -6660, 14890),
                                       (-6650, 14688, -6386, 14882),
                                       (-7258, 12980, -7042, 14385)):
                    x, y = np.mgrid[x0:x1:12, y0:y1:10].reshape(2, -1)
                    samples.append(np.c_[x, y, np.zeros_like(x)])
                probes = np.vstack(samples)
                base = _underside(faces, probes, 1800)
                self.assertLessEqual((base-landscape(self.heights, probes)).max(), 1.)

    def test_apothecary_alley_to_hillside_via_round_gate(self):
        self._walk((-6630, 12656), (-6630, 12860), 230, 275)
        self._walk((-6550, 12860), (-7150, 12860), 230, 275)
        self._walk((-7150, 12860), (-7150, 14500), 230, 575)
        # The released arch has a 3 m crown. Its haunches curve down
        # outside the centre. Test the full 2 m passage and crown separately.
        a, b = (-7150, 14490), (-7150, 14608)
        self._walk(a, b, 540, 575, clearance=260)
        self._walk(a, b, 540, 575, width=60, clearance=300)
        self._walk((-7150, 14606), (-7150, 14784), 540, 575)
        self._walk((-7150, 14784), (-6550, 14784), 540, 575)
        self._walk((-6550, 14784), (-6550, 14575), 540, 575)
        self._walk((-6550, 14575), (-4800, 14615), 540, 575)


class WestLookoutTests(_StreetRoute):
    district = 6
    south_limit = 23500
    anchors = ('Street_D6', 'CONN_D6_123', 'SCN_D6_16_Item_0',
               'SCN_D6_16_Item_1', 'SCN_D6_16_Item_8')

    def test_scripture_room_to_sandalwood_and_lookout(self):
        door = self.rows['BLD_D6_021_Door_01']
        # Local -Y faces out. Start past the sliding leaf and finish
        # on the high side of the kerb, then turn short of the stone drum.
        a, b = world([[0, -30, 0], [0, -311, 0]], door)[:, :2]
        self._walk(a, b, 1790, 1865)
        self._walk((-15316, 23857), (-15276, 24430), 1800, 1870)
        self._walk((-15300, 24250), (-15300, 24602), 1820, 1870)
        self._walk((-15400, 24602), (-14520, 24602), 1820, 1870)

    def test_drying_trays_have_one_level_bearing(self):
        pitch = [r for r in self.rows.values()
                 if r['ownerId'] == 'SCN_D6_16' and r['supportId'] == 'Ground']
        self.assertEqual(len(pitch), 3)
        points = np.vstack([feet(r) for r in pitch])
        self.assertLess(np.ptp(points[:, 2]), .01)
        for kind, faces in self.faces['Street_D6'].items():
            with self.subTest(surface=kind):
                flags = surface(faces, points, 1.)
                self.assertLessEqual(abs(flags-points[:, 2]).max(), 1.)
                self.assertTrue((flags >= landscape(self.heights, points)).all())


class EastHeadlandTests(_StreetRoute):
    district = 6
    south_limit = 17000
    anchors = ('Street_D6', 'PlumTea_Stool', 'SCN_D6_20_Item_0', 'SCN_D6_20_Item_1',
               'SCN_D6_20_Item_2', 'STL_D6_018_Item_0', 'STL_D6_018_Item_1')

    def test_plum_tea_stool_is_on_stone(self):
        # The small table is attached directly to the street. The normal
        # survey of Ground items in the pitch skips its four feet.
        stool = self.rows['PlumTea_Stool']
        self.assertEqual(stool['supportId'], 'Street_D6')
        points = feet(stool)
        self.assertGreater(len(points), 0)
        for kind, faces in self.faces['Street_D6'].items():
            with self.subTest(surface=kind):
                flags = surface(faces, points, 40.)
                self.assertLessEqual(abs(flags-points[:, 2]).max(), 1.)
                self.assertTrue((flags >= landscape(self.heights, points)).all())

    def test_headland_bend_to_plum_water_and_seat(self):
        # Measured in the released SCN_D6_20 work frame. Cross the full
        # width of the corner, then turn in to the two sides of the cart.
        frame = dict(locationCm=[21131, 17608, 2595], yawDeg=141)

        def walk(a, b, width=200):
            start, end = world([[*a, 0], [*b, 0]], frame)[:, :2]
            self._walk(start, end, 2580, 2663, width=width)

        walk((-115, -257), (825, -257))
        walk((176, -367), (176, -107))
        walk((305, -335), (305, -107))
        walk((586, -348), (586, -110))
        # The spur between the tea table and the cart ends at the seat.
        walk((278, -275), (278, 24), width=122)
