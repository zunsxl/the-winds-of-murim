"""Saved instances must stand where the tables put them, inside the bounds the tables give. Unreal is stubbed."""
import importlib
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

STOCK = {"SM_Post": dict(min=[-.1, -.2, 0], max=[.1, .2, 2], group="Street"),
         "SM_Ridge": dict(min=[-900, -900, 0], max=[900, 900, 90], group="Vista")}
ROWS = [dict(mesh="SM_Post", at=[100 * i, 0, 50], yaw=90, group="Street") for i in range(5)]


def load():
    with patch.dict(sys.modules, {"unreal": MagicMock(), "ue_util": MagicMock()}):
        sys.modules.pop("tools.shuangjin.engine.inspect_map", None)
        return importlib.import_module("tools.shuangjin.engine.inspect_map")


class Placement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inspect = load()

    def found(self, rows=ROWS):
        out = {}
        for r in rows:
            scale = r.get("scale", 1)
            out.setdefault(r["mesh"], []).append((tuple(r["at"]), self.inspect.quaternion(r),
                                                  tuple(scale) if isinstance(scale, list) else (scale,) * 3))
        return out

    def test_right_places_pass_in_any_order(self):
        self.assertEqual(self.inspect.misplaced(ROWS, self.found(ROWS[::-1])), {})
        near = [dict(r, at=[r["at"][0] + .4, .3, 50], yaw=-270) for r in ROWS]
        self.assertEqual(self.inspect.misplaced(ROWS, self.found(near)), {})

    def test_a_right_count_in_the_wrong_places_fails(self):
        moved = [*ROWS[1:], dict(ROWS[0], at=[0, 700, 50])]
        self.assertEqual(self.inspect.misplaced(ROWS, self.found(moved)), {"SM_Post": 1})
        self.assertEqual(self.inspect.misplaced(ROWS, self.found([*ROWS[1:], ROWS[1]])), {"SM_Post": 1})  # doubled
        turned = [*ROWS[1:], dict(ROWS[0], yaw=0)]
        self.assertEqual(self.inspect.misplaced(ROWS, self.found(turned)), {"SM_Post": 1})
        self.assertEqual(self.inspect.misplaced(ROWS, {}), {"SM_Post": 5})

    def test_a_wrong_size_or_tilt_is_a_fault_at_the_right_spot(self):
        """Position and heading alone accepted a prop three times its size, leaning over."""
        row = ROWS[0]
        for change in (dict(scale=3), dict(scale=[1, 1, 1.02]), dict(scale=[-1, 1, 1]), dict(pitch=40), dict(roll=25),
                       dict(pitch=.5)):
            with self.subTest(change):
                other = {**row, **change}
                self.assertEqual(self.inspect.misplaced(ROWS, self.found([other, *ROWS[1:]])), {"SM_Post": 1})
                self.assertEqual(self.inspect.misplaced([other], self.found(ROWS[:1])), {"SM_Post": 1})
                self.assertEqual(self.inspect.misplaced([other], self.found([other])), {})
        small = dict(row, scale=.06)
        self.assertEqual(self.inspect.misplaced([small], self.found([dict(row, scale=.12)])), {"SM_Post": 1})

    def test_rotations_follow_the_engine_and_do_not_depend_on_the_angles_written(self):
        q = self.inspect.quaternion
        root = 2 ** -.5
        for row, want in ((dict(yaw=90), (0, 0, root, root)), (dict(pitch=90), (0, -root, 0, root)),
                          (dict(roll=90), (-root, 0, 0, root))):  # FRotator::Quaternion for single axes
            for got, expected in zip(q(row), want):
                self.assertAlmostEqual(got, expected)
        same = q(dict(yaw=10, pitch=100)), q(dict(yaw=190, pitch=80, roll=180))
        self.assertLess(self.inspect.turned(*same), 1e-4)
        self.assertLess(self.inspect.turned(q(dict(yaw=-170)), q(dict(yaw=190))), 1e-4)
        self.assertAlmostEqual(self.inspect.turned(q(dict(yaw=5)), q(dict(yaw=35))), 30)

    def test_window_spots_match_location_direction_and_reach_separately_from_lamps(self):
        window = dict(kind="Window", at=[112.3, 45, 230], cone=[-180, -46, 36], radius=255)
        rows = [window, dict(kind="Room", shadow=True), dict(kind="Fill", owner="D2-01")]
        lamp, fill = MagicMock(), MagicMock()
        lamp.actor_has_tag.side_effect = lambda tag: tag == "MurimUrbanLight"
        lamp.light_component.get_editor_property.return_value = True
        fill.actor_has_tag.side_effect = lambda tag: tag == "MurimLowTierInteriorFill"

        def faults(x=112.29999, yaw=180, pitch=-46, outer=36, radius=255, spot_type=SimpleNamespace):
            fields = dict(outer_cone_angle=outer, attenuation_radius=radius)
            spot = spot_type(actor_has_tag=lambda tag: tag == "MurimWindowLight",
                             get_actor_location=lambda: SimpleNamespace(to_tuple=lambda: (x, 45, 230)),
                             get_actor_rotation=lambda: SimpleNamespace(yaw=yaw, pitch=pitch),
                             light_component=SimpleNamespace(get_editor_property=fields.__getitem__))
            errors = []
            counts = self.inspect.check_lights(rows, [lamp, fill, spot],
                                               lambda label, ok: None if ok else errors.append(label))
            self.assertEqual(counts, (1, 1))
            return errors

        with patch.object(self.inspect.ue, "SpotLight", SimpleNamespace):
            self.assertEqual(faults(), [])  # The saved yaw wraps, and the location has float noise.
            self.assertIn("missing window light", faults(x=120)[0])
            self.assertIn("0 of 1 window lights", faults(spot_type=MagicMock)[0])
            for change in (dict(yaw=179), dict(pitch=-42), dict(outer=35), dict(radius=257)):
                with self.subTest(change):
                    self.assertIn("misdirected window light", faults(**change)[0])

    def test_saved_runoff_needs_the_matching_recipe_positions_and_extents(self):
        source = [[0, 100, 70], [900, -1250, 90]]
        particles = MagicMock()
        particles.bank_outlets.return_value = source
        particles.runoff_signature.return_value = "right"
        api = MagicMock()
        api.MaterialExpressionParticleColor = SimpleNamespace
        api.MaterialEditingLibrary.get_material_property_input_node.return_value = SimpleNamespace()
        api.EditorAssetLibrary.get_metadata_tag.return_value = "right"
        arrays = api.NiagaraDataInterfaceArrayFunctionLibrary
        positions = [SimpleNamespace(x=x, y=y, z=z) for x, y, z in source]
        arrays.get_niagara_array_position.return_value = positions
        arrays.get_niagara_array_vector.return_value = [SimpleNamespace(x=30, y=30, z=30) for _ in source]

        def faults():
            errors = []
            self.inspect.check_runoff([], lambda label, ok: None if ok else errors.append(label))
            return errors

        with patch.dict(sys.modules, {"assemble": MagicMock(), "particles": particles}), patch.object(self.inspect, "ue", api):
            self.assertEqual(faults(), [])
            positions.reverse()
            self.assertIn("positions", faults()[0])
            positions.reverse()
            arrays.get_niagara_array_vector.return_value.pop()
            self.assertIn("extents", faults()[0])
            api.EditorAssetLibrary.get_metadata_tag.return_value = "stale"
            self.assertIn("recipe", faults()[0])
            particles.bank_runoff.assert_not_called()

    def test_bounds_come_from_the_tables_and_a_difference_is_a_fault(self):
        lo, hi = self.inspect.table_bounds([*ROWS, dict(mesh="SM_Ridge", at=[0, 0, 0], yaw=0, group="Vista")], STOCK)
        for got, want in zip((*lo, *hi), (-20, -10, 50, 420, 10, 250)):
            self.assertAlmostEqual(got, want)
        self.assertEqual(self.inspect.bounds_faults(lo, hi, lo, hi), [])
        self.assertEqual(len(self.inspect.bounds_faults(lo, hi, lo, [hi[0] + 5000, *hi[1:]])), 1)
        self.assertTrue(self.inspect.bounds_faults(lo, hi, [1e12] * 3, [-1e12] * 3))  # nothing drawn

    def test_detail_sublevel_split_and_wider_nanite_sectors(self):
        with patch.dict(sys.modules, {"unreal": MagicMock(), "ue_util": MagicMock()}):
            sys.modules.pop("tools.shuangjin.engine.assemble", None)
            assemble = importlib.import_module("tools.shuangjin.engine.assemble")
        seg = ((-25500.0, 4700.0, 650.0), (-23300.0, 8100.0, 900.0))
        prop = {"min": [-0.5, -0.5, 0.0], "max": [0.5, 0.5, 1.0], "nanite": True, "slots": ["Wood"]}
        # Far prop (including fair-weather props) with finite cull distance defers to Detail; near prop and cull=0 stay in Persistent.
        self.assertTrue(assemble.is_detail_placement({"group": "Furniture", "at": [10000.0, 0.0, 0.0]}, prop, seg))
        self.assertFalse(assemble.is_detail_placement({"group": "Furniture", "at": [-23000.0, 7000.0, 700.0]}, prop, seg))
        self.assertTrue(assemble.is_detail_placement({"group": "Furniture", "fair": True, "at": [10000.0, 0.0, 0.0]}, prop, seg))
        self.assertFalse(assemble.is_detail_placement({"group": "Houses", "at": [10000.0, 0.0, 0.0]}, prop, seg))
        # Nanite meshes use 270 m sectors; non-Nanite use 180 m sectors.
        self.assertEqual(assemble.batch_sector({"group": "Trade", "at": [26000.0, 0.0, 0.0]}, prop, 1.0), (0, 0))
        non_nanite = {**prop, "nanite": False}
        self.assertEqual(assemble.batch_sector({"group": "Trade", "at": [26000.0, 0.0, 0.0]}, non_nanite, 1.0), (1, 0))


if __name__ == "__main__":
    unittest.main()
