"""Check the city cloud graph and cache in ordinary Python, without launching Unreal."""
import hashlib
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, call, patch


class SkyMaterialTests(unittest.TestCase):
    def setUp(self):
        recipe = Path(__file__).with_name("sky_material.py")
        spec = importlib.util.spec_from_file_location("city_cloud", recipe)
        m = self.m = importlib.util.module_from_spec(spec)
        self.ue = Mock()
        self.ue.CustomInput.side_effect = lambda: Mock(fields={})
        self.ue.CustomOutput.side_effect = lambda: Mock(fields={})
        self.edit = self.ue.MaterialEditingLibrary
        self.edit.recompile_material.return_value = []
        self.mat = object()
        self.nodes = []
        self.links = []
        self.edit.get_material_expressions.return_value = self.nodes
        self.edit.get_num_material_expressions.side_effect = lambda mat: len(self.nodes)
        self.edit.delete_material_expression.side_effect = lambda mat, node: self.nodes.remove(node)

        def make(mat, kind, x, y):
            node = Mock(kind=kind, fields={})
            self.nodes.append(node)
            return node

        def props(obj, **fields):
            if obj is not self.mat:
                obj.fields.update(fields)

        self.edit.create_material_expression.side_effect = make
        self.edit.connect_material_expressions.side_effect = lambda *a: self.links.append(a) or True
        util = Mock(FALLBACKS="/Game/Shuangjin/Engine", props=props)
        util.create.return_value = self.mat
        util.load.side_effect = lambda path: path
        util.assets.get_metadata_tag.return_value = "old"
        with patch.dict(sys.modules, {"unreal": self.ue, "ue_util": util}):
            spec.loader.exec_module(m)

    def test_refresh_uses_the_same_effects_as_assembly_and_rejects_bad_input(self):
        assembly, tables = Mock(), Mock()
        rows = [dict(kind="Drain", at=[1, 2, 3])]
        with patch.dict(sys.modules, {"assemble": assembly, "tables": tables}):
            tables.read.return_value = ({"effects": rows}, ["invalid position"])
            with self.assertRaisesRegex(RuntimeError, "invalid position"):
                self.m.main()
            assembly.weather_assets.assert_not_called()
            tables.read.return_value = ({"effects": rows}, [])
            self.m.main()
            assembly.weather_assets.assert_called_once_with(rows)

    def test_city_volume_is_bound_to_existing_world_state_and_texture(self):
        self.assertIs(self.m.build(), self.mat)
        self.assertEqual(self.m.create.call_args.args[:3], ("/Game/Shuangjin/Engine", "M_CityCloud", self.ue.Material))
        field, = [n for n in self.nodes if n.kind is self.ue.MaterialExpressionCustom]
        self.assertEqual(field.fields["code"], self.m.FIELD)
        self.assertEqual(field.fields["additional_outputs"][0].fields["output_name"], "Sheet")
        links = {name: (src, pin) for src, pin, dest, name in self.links if dest is field}
        self.assertEqual(list(links), [pin.fields["input_name"] for pin in field.fields["inputs"]])
        self.assertIs(links["P"][0].kind, self.ue.MaterialExpressionWorldPosition)
        self.assertIs(links["H"][0].kind, self.ue.MaterialExpressionCloudSampleAttribute)
        self.assertEqual(links["H"][1], "NormAltitudeInLayer")
        for key, name in (("Cover", "CloudCoverage"), ("Rain", "RainIntensity"), ("Sun", "SunDirection"),
                          ("WindTime", "WindTime"), ("WindDir", "WindDirection")):
            src, pin = links[key]
            self.assertIs(src.kind, self.ue.MaterialExpressionCollectionParameter)
            self.assertEqual(src.fields, {"collection": "/Game/Core/MPC_MurimWorldState", "parameter_name": name})
        self.assertEqual(links["Noise"][0].fields, {"parameter_name": "CloudNoise",
                         "texture": "/Game/VFX/T_Sky_CloudNoise",
                         "sampler_type": self.ue.MaterialSamplerType.SAMPLERTYPE_MASKS})
        advanced, = [n for n in self.nodes if n.kind is self.ue.MaterialExpressionVolumetricAdvancedMaterialOutput]
        self.assertIs(advanced.fields["gray_scale_material"], True)
        props = self.ue.MaterialProperty
        self.edit.connect_material_property.assert_has_calls(
            [call(field, "", props.MP_SUBSURFACE_COLOR), call(field, "Sheet", props.MP_EMISSIVE_COLOR)])
        self.edit.recompile_material.assert_called_once_with(self.mat)
        self.m.save.assert_called_once_with(self.mat)

    def test_matching_graph_is_reused_and_a_changed_field_rebuilds(self):
        tag = hashlib.sha256(self.m.FIELD.encode()).hexdigest()[:16]
        self.m.assets.get_metadata_tag.return_value = tag
        previous = [object() for _ in range(11)]
        self.nodes.extend(previous)
        self.assertIs(self.m.build(), self.mat)
        self.edit.delete_material_expression.assert_not_called()
        self.m.save.assert_not_called()
        self.m.FIELD += "\n// changed\n"
        self.m.build()
        self.assertEqual(self.edit.delete_material_expression.call_args_list,
                         [call(self.mat, node) for node in reversed(previous)])
        self.assertEqual(sum(n.kind is self.ue.MaterialExpressionCustom for n in self.nodes), 1)
        self.m.assets.set_metadata_tag.assert_called_once_with(
            self.mat, "SJXSource", hashlib.sha256(self.m.FIELD.encode()).hexdigest()[:16])

    def test_a_stale_output_stops_rebuild_before_authoring_or_saving(self):
        self.nodes.append(object())
        self.edit.delete_material_expression.side_effect = None
        with self.assertRaisesRegex(RuntimeError, "clear"):
            self.m.build()
        self.edit.create_material_expression.assert_not_called()
        self.m.assets.set_metadata_tag.assert_not_called()
        self.m.save.assert_not_called()

    def test_unconnected_rain_or_emission_or_reported_compile_error_is_never_cached(self):
        for failure in ("input", "output", "compiler"):
            with self.subTest(failure=failure):
                self.edit.connect_material_expressions.side_effect = lambda *a: failure != "input" or a[-1] != "Rain"
                self.edit.connect_material_property.side_effect = lambda *a: failure != "output" or a[1] != "Sheet"
                self.edit.recompile_material.return_value = ["error"] if failure == "compiler" else []
                with self.assertRaises(RuntimeError):
                    self.m.build()
                self.m.assets.set_metadata_tag.assert_not_called()
                self.m.save.assert_not_called()


if __name__ == "__main__":
    unittest.main()
