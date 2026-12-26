"""Check the city weather graph and its cache without opening the editor."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch


class Node:
    def __init__(self, **values):
        self.values = values

    def get_editor_property(self, key):
        return self.values[key]

    def set_editor_property(self, key, value):
        self.values[key] = value


class Sample(Node):
    pass


class Custom(Node):
    pass


class WeatherTests(unittest.TestCase):
    def setUp(self):
        here = Path(__file__).resolve().parent
        spec = importlib.util.spec_from_file_location("particles", here / "particles.py")
        p = self.particles = importlib.util.module_from_spec(spec)
        ue = Mock(MaterialExpressionTextureSample=Sample, MaterialExpressionCustom=Custom)
        self.enterContext(patch.dict(sys.modules, {"unreal": ue}))
        self.enterContext(patch.object(sys, "path", [str(here), str(here.parents[2]), *sys.path]))
        spec.loader.exec_module(p)
        self.master = Mock()
        self.master.get_path_name.return_value = "/Game/Shuangjin/Engine/M_CityWeatherSprites"
        self.roof = Mock()
        self.roof.get_name.return_value = "T_SJ_Shelter"
        old = Mock()
        old.get_name.return_value = "T_Shuangjin_Mask_InteriorDry"
        self.original = [Sample(texture=old), Custom(description="Roof footprint", code="BoxXY"),
                         Custom(description="Shuangjin exposure", code="DryMask.gb")]
        self.nodes = copy.deepcopy(self.original)
        p.edit.get_material_expressions.return_value = self.nodes
        p.edit.get_statistics.return_value.num_pixel_shader_instructions = 120
        p.exists = Mock(return_value=False)
        p.load = Mock(return_value=self.roof)
        p.assets.duplicate_asset.return_value = self.master
        p.save = Mock()

    def test_city_height_and_projection_replace_the_legacy_mask_only_on_the_copy(self):
        p = self.particles
        self.assertIs(p.weather_material(), self.master)
        p.assets.duplicate_asset.assert_called_once_with(
            p.MOTION + "M_SJ_WeatherSprites", p.FALLBACKS + "/M_CityWeatherSprites")
        p.load.assert_called_once_with("/Game/Shuangjin/Textures/T_SJ_Shelter")
        tap, uv, exposure = self.nodes
        self.assertIs(tap.values["texture"], self.roof)
        self.assertIn("P.xy / 60000.0 + .5", uv.values["code"])
        self.assertIn("abs(P.xy) >= 30000.0", exposure.values["code"])
        self.assertIn("P.z - DryMask.r", exposure.values["code"])
        self.assertNotIn("DryMask.gb", exposure.values["code"])
        self.assertEqual(self.original[2].values["code"], "DryMask.gb")
        p.save.assert_called_once_with(self.master)
        p.exists.return_value = True
        p.load.side_effect = [self.roof, self.master]
        p.weather_material()
        p.edit.recompile_material.assert_called_once_with(self.master)
        p.save.assert_called_once_with(self.master)

    def test_missing_clip_or_shader_rejects_the_graph(self):
        p = self.particles
        missing = self.nodes.pop()
        with self.assertRaisesRegex(RuntimeError, "Shuangjin exposure"):
            p.weather_material()
        self.nodes.append(missing)
        p.edit.get_statistics.return_value.num_pixel_shader_instructions = 0
        with self.assertRaisesRegex(RuntimeError, "no compiled shader"):
            p.weather_material()
        p.save.assert_not_called()

    def test_existing_rain_and_snow_instances_are_reparented_on_recipe_change(self):
        p = self.particles
        p.LEAVES, p.WISPS = {}, {}
        p.weather_material = Mock(return_value=self.master)
        p.nothing = Mock()
        p.exists.return_value = True
        local = {f"{p.FALLBACKS}/MI_City{name}": Node(parent="legacy") for name in p.FALLING}
        p.load.side_effect = lambda path: local.get(path, Mock())
        p.edit.set_material_instance_parent.side_effect = lambda m, parent: m.set_editor_property("parent", parent)
        p.edit.set_material_instance_scalar_parameter_value.side_effect = Node.set_editor_property
        p.edit.get_material_instance_scalar_parameter_value.side_effect = Node.get_editor_property
        p.build_all()
        self.assertEqual(p.edit.update_material_instance.call_count, 2)
        for instance in local.values():
            self.assertIs(instance.values["parent"], self.master)
            self.assertIn("NearFadeStartCm", instance.values)
        p.assets.duplicate_asset.assert_not_called()


if __name__ == "__main__":
    unittest.main()
