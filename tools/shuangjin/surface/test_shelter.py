"""Inspect both generated ground shaders without loading an editor or compiling HLSL."""
import importlib.util
import math
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import Mock, patch


class ShelterTests(unittest.TestCase):
    def test_pooled_water_requires_an_open_level_surface(self):
        source = Path(__file__).with_name("build_materials.py")
        spec = importlib.util.spec_from_file_location("build_materials", source)
        materials = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(materials)
        for name in ("Ground", "Blend"):
            with self.subTest(master=name), patch.object(materials, "Graph") as graph:
                materials.MASTERS[name]()
                g = graph.return_value
                inputs, code = next(c.args[2:4] for c in g.code.call_args_list if c.args[0] == "Surface, age and weather")
                self.assertIn("#define SJ_GROUND 1", code)
                materials.EAL.load_asset.assert_any_call("/Game/Shuangjin/Textures/T_SJ_Shelter")
                g.node.assert_any_call("TextureObject", texture=materials.EAL.load_asset.return_value,
                                       sampler_type=materials.ST.SAMPLERTYPE_LINEAR_COLOR)
                self.assertIs(inputs["Roof"], g.node.return_value)
                g.mpc.assert_any_call("PuddleFill")
                # A dirty gutter can make deepness positive even when level is zero.
                # Both the reflective pool and its rim must fade to zero under cover.
                self.assertRegex(code, r"float catchment\s*=\s*smoothstep\([^;]*\bup\)\s*\*\s*smoothstep\([^;]*\bexpo\)")
                self.assertRegex(code, r"float level\s*=\s*catchment\s*\*")
                self.assertRegex(code, r"float pool\s*=\s*catchment\s*\*")
                self.assertRegex(code, r"float rim\s*=\s*[^;]*\*\s*level\b")

    def test_far_land_is_broad_patches_and_a_leaf_keeps_its_normal_on_both_faces(self):
        source = Path(__file__).with_name("build_materials.py")
        spec = importlib.util.spec_from_file_location("build_materials", source)
        materials = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(materials)
        far = materials.SURFACE[materials.SURFACE.index("// Far country"):]
        self.assertIn("nt = lerp(nt, float3(0., 0., 1.), far_);", far)
        self.assertNotIn("V.gb", far)
        with patch.object(materials, "Graph") as graph:
            materials.MASTERS["Ground"]()
            self.assertEqual([c.kwargs["mip"] for c in graph.return_value.tex.call_args_list if "mip" in c.kwargs], [5])
        with patch.object(materials, "Graph") as graph:
            materials.MASTERS["Leaf"]()
            inputs, code = next(c.args[2:4] for c in graph.return_value.code.call_args_list if c.args[0] == "Leaf")
            graph.return_value.node.assert_any_call("TwoSidedSign")
            self.assertIn("Side", inputs)
            self.assertRegex(code, r"ONormal = [^;]*\*Side;")
            # Leaves keep their colour while the sun is just below the horizon. The rain hour, 18:30, has it at -6 degrees.
            low, high = (float(x) for x in re.search(r"float day = smoothstep\((-?[.\d]+), (-?[.\d]+), SunDir\.z\)", code).groups())
            self.assertLess(high, math.sin(math.radians(-6.2)))
            self.assertGreater(low, math.sin(math.radians(-25)))            # and lose it well before the middle of the night

    def test_low_water_does_not_show_open_sky_through_a_bridge(self):
        source = Path(__file__).with_name("build_materials.py")
        spec = importlib.util.spec_from_file_location("build_materials", source)
        materials = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(materials)
        with patch.object(materials, "Graph") as graph:
            materials.MASTERS["Water"]()
        g = graph.return_value
        inputs, code = next(c.args[2:4] for c in g.code.call_args_list if c.args[0] == "Estuary")
        self.assertIn("Roof", inputs)
        self.assertIn("[branch] if (Gust.w > .5)", code)                    # Epic has real reflections and must not pay or change
        self.assertEqual(sum(c.args[1] == "SPECULAR" for c in g.out.call_args_list), 1)
        self.assertIn("abs(clip.xy/max(clip.w, 1.))*5. - 4.", code)         # the engine's own fade, SSRTRayCast.ush


if __name__ == "__main__":
    unittest.main()
