"""Offline checks on the generated wall shader and actual joinery paint. No editor or DCC."""
import importlib.util
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from tools.shuangjin.arch.joinery import skin
from tools.shuangjin.common.meshkit import Mesh
from tools.shuangjin.infra import kit, walls
from tools.shuangjin.surface.test_rain import HLSL, Vec, run, translate


def shader(materials, master):
    with patch.object(materials, "Graph") as graph:
        materials.MASTERS[master]()
        calls = graph.return_value.code.call_args_list
        return next(c.args[3] for c in calls if c.args[0] == "Surface, age and weather")


class PlasterRunoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("build_materials", Path(__file__).with_name("build_materials.py"))
        cls.materials = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(cls.materials)
        cls.code = shader(cls.materials, "Plaster")
        cls.branch = cls.code.split("float thread =", 1)[1].split("#if SJ_CORE", 1)[1].split("#else", 1)[0]

    def test_only_painted_ledge_can_start_a_run_at_the_same_tile_phase(self):
        self.assertIn("#define SJ_CORE 1", self.code)
        self.assertNotIn("S.r", self.branch)
        self.assertIn("float run = head*(.10 + .80*thread);", self.branch)
        low, high = map(float, re.search(r"float head = smoothstep\(([.\d]+), ([.\d]+), VC\.r\)", self.branch).groups())
        # A short sill above a 5.5 m panel. The streak texture has identical
        # coordinates one 4 m repeat below, where the mesh carries no sill.
        for kind in ("plaster", "damp"):
            wall = Mesh("test")
            skin(wall, (0, 0), (4.5, 0), 0, 5.5, kind, drip=(1, 2), edges=False)
            x, _, z = np.vstack(wall.v).T
            red = np.vstack(wall.c)[:, 0]
            sill = (x >= 1) & (x <= 2)
            self.assertGreater(red[sill & (z == 5.5)].min(), low)
            self.assertLess(red[~sill].max(), low)
            self.assertLess(red[z < 2].max(), low)
            self.assertLess(low, high)
            self.assertLessEqual(high, 1)

    def test_room_and_foot_do_not_turn_soot_or_splash_into_drips(self):
        self.assertIn("float room = smoothstep(.90, .99, shelter);", self.code)
        self.assertIn("smoothstep(25., 65., P.z - Origin.z)", self.branch)
        self.assertIn("float upright = smoothstep(.70, .95, wall);", self.branch)
        self.assertIn("head *= upright*(1. - room)*(1. - saturate(Dry));", self.branch)
        self.assertIn("float mark = lerp(foot*.6, max(run*.62, foot*.45), Runs);", self.code)
        self.assertIn("alb = lerp(alb, alb*GrimeTint, dirt);", self.code)

    def test_world_space_court_damp_does_not_start_fine_threads(self):
        # SJ-03. The foot of the plaster is 10.62 m above datum. Both its height
        # and its red damp paint clear the thresholds used for a house sill.
        screen = Mesh("SM_CourtWalls")
        walls.plaster(screen, kit.Axis(300, 271, -1, 0), 11, 10.62, lambda _: 12.66,
                      np.random.default_rng(271), 9601, .42)
        z = screen.v[0][:, 2]
        red = screen.c[0][:, 0]
        self.assertGreater(z.min() * 100, 65)
        self.assertGreater(red[z < 10.72].max(), .65)
        bypass = "head *= step(1., dot(Origin, Origin));"
        self.assertLess(self.branch.index(bypass), self.branch.index("float run = head"))
        self.assertLess(self.branch.index(bypass), self.branch.index("thread = lerp"))
        self.assertIn("float dirt = saturate(g*.42", self.code)
        # The baked screen stays at the origin. Even a house centred on the
        # plan has a local grade, so the guard must include the Z component.
        for placement, expected in ((kit.city_row(screen.name), False),
                                    (kit.row("house", 225, 275, 10), True)):
            origin = placement["at"]
            self.assertEqual(np.dot(origin, origin) >= 1, expected)

    def test_plain_lime_keeps_mean_uptake_without_repeating_wet_threads(self):
        self.assertIn("float thread = smoothstep(.42, .95, S.g);", self.code)
        self.assertIn("thread = lerp(thread, .315, upright*(1. - head));", self.branch)
        # sets_shared.streaks equalises the green channel.
        t = np.clip((np.linspace(0, 1, 4096) - .42) / (.95 - .42), 0, 1)
        self.assertAlmostEqual((t * t * (3 - 2 * t)).mean(), .315, places=3)
        self.assertIn("float wet = saturate(Wet*hit);", self.code)

    def test_a_salt_edge_needs_an_exposed_source_and_intact_lime(self):
        start = self.code.index("float lowCoat =")
        code = translate(self.code[start:self.code.index("#endif", start)], False, False)

        def coat(z=12., wear=.5, damp=0., origin=(120., -160., 800.), **over):
            v = dict(HLSL, step=lambda edge, x: float(x >= edge),
                     VC=Vec([.2, wear, damp, 0.]), P=Vec([0., 0., z + origin[2]]), Origin=Vec(origin),
                     M2=Vec([.9, .5, .5, .5]), ORM=Vec([.9, .8, .5]), S=Vec([.5, .5, .5]), upright=1.,
                     gone=0., room=0., Dry=0., expo=1., Wet=0., run=0., rough=.8, alb=Vec([.32, .30, .28]))
            v.update(over)
            run(code, v)
            return v

        # A damp exterior and a wet, world-space court wall have different datums.
        self.assertGreater(coat()["wash"], .90)
        self.assertGreater(coat(z=1080., damp=.52, origin=(0., 0., 0.))["wash"], .90)
        for case in (dict(z=120.), dict(wear=0.), dict(room=1.), dict(Dry=1.), dict(gone=1.),
                     dict(origin=(0., 0., 0.)), dict(upright=0.)):
            np.testing.assert_array_equal(coat(**case)["alb"].data, [.32, .30, .28])
        # Only the drying boundary brightens. It fades during a fresh shower.
        dry, wet = (coat(z=200., damp=.23, Wet=rain) for rain in (0., 1.))
        self.assertGreater(dry["chalk"], .8)
        self.assertGreater(dry["rough"], wet["rough"])
        self.assertGreater(dry["alb"].x, wet["alb"].x)

    def test_non_plaster_retains_the_original_tile_and_rain_response(self):
        for master in ("Surface", "Ground", "Blend"):
            with self.subTest(master=master):
                code = shader(self.materials, master)
                self.assertIn("#define SJ_CORE 0", code)
                # Select the #else branch of the runoff calculation as these masters do.
                plain = code.split("float thread =", 1)[1].split("#else", 1)[1].split("#endif", 1)[0]
                self.assertEqual(re.sub(r"//[^\n]*", "", plain).strip(), "float run = smoothstep(1. - g, 1.75 - g, S.r);")
                self.assertIn("float hit = expo*lerp(.50 + .28*thread + .22*M1.g,", code)


if __name__ == "__main__":
    unittest.main()
