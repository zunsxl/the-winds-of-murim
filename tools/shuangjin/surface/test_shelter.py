"""Inspect both generated ground shaders without loading an editor or compiling HLSL."""
import importlib.util
from pathlib import Path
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


if __name__ == "__main__":
    unittest.main()
