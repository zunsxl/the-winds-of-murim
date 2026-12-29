"""Check the city weather graph and its cache without opening the editor."""
import copy
import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

from tools.shuangjin.surface.test_rain import HLSL, run, translate


class Node:
    def __init__(self, **values):
        self.values = values

    def get_editor_property(self, key):
        return self.values[key]

    def set_editor_property(self, key, value):
        self.values[key] = value


class Sample(Node):
    pass


class Texture(Node):
    pass


class Custom(Node):
    pass


class Scalar(Node):
    pass


class StaticSwitch(Node):
    pass


class WeatherTests(unittest.TestCase):
    def setUp(self):
        here = Path(__file__).resolve().parent
        spec = importlib.util.spec_from_file_location("particles", here / "particles.py")
        p = self.particles = importlib.util.module_from_spec(spec)
        ue = Mock(MaterialExpressionTextureSample=Sample, MaterialExpressionCustom=Custom,
                  MaterialExpressionScalarParameter=Scalar, MaterialExpressionTextureObject=Texture,
                  MaterialExpressionStaticSwitchParameter=StaticSwitch, CustomInput=Node, CustomOutput=Node)
        for kind in ("TextureCoordinate", "ParticleRandom", "ParticleRelativeTime", "PixelDepth", "SceneDepth", "DepthFade"):
            setattr(ue, "MaterialExpression" + kind, type(kind, (Node,), {}))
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
        tap, uv, exposure = self.nodes
        self.place = Node()
        uv.values["upstream"] = [self.place]
        tap.values["upstream"] = [uv]
        exposure.values["upstream"] = [tap]
        self.gate = Scalar(parameter_name="UseRainMPC")
        self.boost = Scalar(parameter_name="EmissiveBoost")
        self.pixel = ue.MaterialExpressionPixelDepth()
        self.seed = ue.MaterialExpressionParticleRandom()
        self.age = ue.MaterialExpressionParticleRelativeTime()
        self.nodes.extend([Scalar(parameter_name="UseSnowMPC"), self.gate, ue.MaterialExpressionTextureCoordinate(),
                           self.seed, self.age, self.pixel, self.boost])
        self.fade = ue.MaterialExpressionDepthFade(upstream=[self.gate, self.pixel, self.age])
        self.alpha = Node(upstream=[self.fade, exposure])
        self.light = Node(upstream=[self.boost, self.seed])
        self.nodes.extend([self.fade, self.alpha, self.light])
        self.opacity = ue.MaterialProperty.MP_OPACITY
        self.emission = ue.MaterialProperty.MP_EMISSIVE_COLOR
        self.outputs = {self.opacity: (self.alpha, ""), self.emission: (self.light, "RGB")}

        def make(master, cls, x, y):
            self.assertIs(master, self.master)
            node = cls()
            self.nodes.append(node)
            return node

        def connect(node, pin, field, name):
            field.values.setdefault("connections", {})[name] = (node, pin)
            return True

        def output(node, pin, prop):
            self.outputs[prop] = (node, pin)
            return True

        def inputs(master, node):
            if "connections" not in node.values:
                return node.values.get("upstream", [])
            links = node.values["connections"]
            if "inputs" in node.values:
                return [links.get(pin.values["input_name"], (None, ""))[0] for pin in node.values["inputs"]]
            return [links.get("True", (None, ""))[0], links.get("False", (None, ""))[0]]

        def input_output_name(node, source):
            for linked_node, pin in node.values.get("connections", {}).values():
                if linked_node is source:
                    return pin
            return ""

        p.edit.create_material_expression.side_effect = make
        p.edit.connect_material_expressions.side_effect = connect
        p.edit.connect_material_property.side_effect = output
        p.edit.get_material_property_input_node.side_effect = lambda master, prop: self.outputs[prop][0]
        p.edit.get_material_property_input_node_output_name.side_effect = lambda master, prop: self.outputs[prop][1]
        p.edit.get_inputs_for_material_expression.side_effect = inputs
        p.edit.get_input_node_output_name_for_material_expression.side_effect = input_output_name
        p.edit.get_material_expressions.return_value = self.nodes
        p.edit.get_statistics.return_value.num_pixel_shader_instructions = 120
        p.exists = Mock(return_value=False)
        p.load = Mock(return_value=self.roof)
        p.assets.duplicate_asset.return_value = self.master
        p.save = Mock()

    def test_effect_cells_preserve_order_and_skip_individual_flames(self):
        rows = [dict(kind=kind, at=[x, 0, 200]) for kind, x in
                (("Drip", 2), ("Hearth", 2), ("Drain", -1), ("Drip", 1), ("Beacon", 7),
                 ("Drain", 0), ("Drip", 18000))]
        self.assertEqual(self.particles.effect_cells(rows, 18000), {
            ("Drip", (0, 0)): [rows[0], rows[3]], ("Drain", (-1, 0)): [rows[2]],
            ("Drain", (0, 0)): [rows[5]], ("Drip", (1, 0)): [rows[6]],
        })

    def test_bank_runoff_uses_only_the_whole_bank_batch(self):
        from tools.shuangjin.common.frame import STAGE
        import json

        rows = [row for path in sorted((STAGE / "Placements").glob("effects_*.json"))
                for row in json.loads(path.read_text(encoding="utf-8"))["rows"]]
        expected = [[832, 6084.2, 824.7], [1747.6, 4713.7, 884.6], [2661.3, 3341.8, 940.0],
                    [3574.7, 1969.8, 1006.1], [4490.4, 599.3, 1063.7]]
        pick = self.particles.bank_outlets
        self.assertEqual(pick(rows, 18000, 64), expected)
        omitted = [r["at"] for r in rows if r["kind"] == "Drain" and r["owner"] == "Bank wall"
                   and r["at"] not in expected]
        self.assertEqual(omitted, [[-995, 8828.1, 750.6], [-81.5, 7456.1, 790.5]])
        changed = copy.deepcopy(rows)
        next(r for r in changed if r["at"] == expected[-1])["at"][0] -= 100
        with self.assertRaisesRegex(RuntimeError, "orientation"):
            pick(changed, 18000, 64)
        with self.assertRaisesRegex(RuntimeError, "grouping"):
            pick(rows + [dict(kind="Drain", owner="Quay", at=expected[0])], 18000, 64)

    def test_bank_runoff_build_and_cache_do_not_edit_shared_rain(self):
        p = self.particles
        p.lit = Mock()
        system = p.ue.MurimVfxBuilderLibrary.build_crossings_bank_runoff.return_value
        system.get_path_name.return_value = p.RUNOFF_SYSTEM + ".NS_CrossingsBankRunoff"
        rows = [dict(kind="Drain", owner="Bank wall", at=[10 + 2*i, 20 - 3*i, 100]) for i in range(5)]
        self.assertIs(system, p.bank_runoff(rows, 18000, 64))
        p.lit.assert_called_once_with("BankRunoff", *p.RUNOFF, folder="/Game/VFX/Crossings", particle_light=True)
        p.save.assert_called_once_with(system)
        p.exists.return_value = True
        p.load.return_value = system
        p.assets.get_metadata_tag.return_value = p.assets.set_metadata_tag.call_args.args[2]
        self.assertIs(system, p.bank_runoff(rows, 18000, 64))
        p.save.assert_called_once_with(system)
        rows[2]["at"][2] += 1
        p.bank_runoff(rows, 18000, 64)
        self.assertEqual(p.save.call_count, 2)
        p.assets.duplicate_asset.assert_not_called()

    def test_city_height_and_projection_replace_the_legacy_mask_only_on_the_copy(self):
        p = self.particles
        self.assertIs(p.weather_material(), self.master)
        p.assets.duplicate_asset.assert_called_once_with(
            p.MOTION + "M_SJ_WeatherSprites", p.FALLBACKS + "/M_CityWeatherSprites")
        self.assertEqual({call.args for call in p.load.call_args_list}, {("/Game/Shuangjin/Textures/T_SJ_Shelter",)})
        tap, uv, exposure = self.nodes[:3]
        self.assertIs(tap.values["texture"], self.roof)
        self.assertIn("P.xy / 60000.0 + .5", uv.values["code"])
        self.assertIn("abs(P.xy) >= 30000.0", exposure.values["code"])
        self.assertIn("P.z - DryMask.r", exposure.values["code"])
        self.assertNotIn("DryMask.gb", exposure.values["code"])
        self.assertEqual(self.original[2].values["code"], "DryMask.gb")
        p.save.assert_called_once_with(self.master)
        p.exists.return_value = True
        p.load.side_effect = lambda path: self.master if path.endswith("M_CityWeatherSprites") else self.roof
        p.weather_material()
        p.edit.recompile_material.assert_called_once_with(self.master)
        p.save.assert_called_once_with(self.master)

    def test_missing_clip_or_shader_rejects_the_graph(self):
        p = self.particles
        missing = self.nodes.pop(2)
        with self.assertRaisesRegex(RuntimeError, "Shuangjin exposure"):
            p.weather_material()
        self.nodes.append(missing)
        p.edit.get_statistics.return_value.num_pixel_shader_instructions = 0
        with self.assertRaisesRegex(RuntimeError, "no compiled shader"):
            p.weather_material()
        p.save.assert_not_called()

    def _glint_node(self):
        return next(n for n in self.nodes if isinstance(n, Custom) and n.values.get("description") == self.particles.RAIN_NODE)

    def test_rain_keeps_existing_alpha_emissive_and_time_inputs(self):
        p = self.particles
        p.weather_material()
        sw_alpha, out_a = self.outputs[self.opacity]
        sw_light, out_l = self.outputs[self.emission]
        self.assertEqual((out_a, out_l), ("", ""))
        self.assertIsInstance(sw_alpha, StaticSwitch)
        self.assertIsInstance(sw_light, StaticSwitch)
        self.assertEqual(sw_alpha.values["parameter_name"], p.RAIN_SWITCH_PARAM)
        self.assertEqual(sw_light.values["parameter_name"], p.RAIN_SWITCH_PARAM)
        self.assertIs(sw_alpha.values["default_value"], False)
        self.assertIs(sw_light.values["default_value"], False)
        glint = self._glint_node()
        self.assertEqual(sw_alpha.values["connections"], {"True": (glint, ""), "False": (self.alpha, "")})
        self.assertEqual(sw_light.values["connections"], {"True": (glint, "DropLight"), "False": (self.light, "RGB")})
        pins = glint.values["connections"]
        self.assertEqual([call.args[1] for call in p.edit.create_material_expression.call_args_list],
                         [p.ue.MaterialExpressionSceneDepth, p.ue.MaterialExpressionCustom, Texture, Custom,
                          StaticSwitch, StaticSwitch])
        self.assertEqual(tuple(pins), ("SourceAlpha", "SourceLight", "UseRain", "StripUV", "DropSeed", "DropAge",
                                       "DropZ", "BackdropZ", "Eave"))
        eave = pins["Eave"][0]
        self.assertEqual(eave.values["description"], p.EAVE_NODE)
        self.assertIs(eave.values["connections"]["P"][0], self.place)
        self.assertIs(eave.values["connections"]["Roof"][0].values["texture"], self.roof)
        self.assertIn("/ 60000.0 + 0.5", eave.values["code"])
        self.assertNotIn("SPAN", eave.values["code"])
        self.assertEqual(pins["SourceAlpha"], (self.alpha, ""))
        self.assertEqual(pins["SourceLight"], (self.light, "RGB"))
        self.assertEqual(pins["UseRain"], (self.gate, ""))
        for key, kind in (("StripUV", "TextureCoordinate"), ("DropSeed", "ParticleRandom"),
                          ("DropAge", "ParticleRelativeTime"), ("DropZ", "PixelDepth"), ("BackdropZ", "SceneDepth")):
            self.assertIsInstance(pins[key][0], getattr(p.ue, "MaterialExpression" + kind))
        self.assertIn("if (UseRain < 0.5) return SourceAlpha;", glint.values["code"])
        self.assertIn("DropLight = SourceLight;", glint.values["code"])
        code = glint.values["code"]
        self.assertIn("return SourceAlpha * body;", code)
        self.assertNotIn("Time", code)
        self.assertIn("float gap = max(BackdropZ - DropZ, 0.0);", code)
        self.assertIn("smoothstep(1200.0, 5200.0, gap)", code)
        p.ue.MurimVfxBuilderLibrary.build_weather_niagara_system.assert_not_called()

    def test_a_large_drop_shows_before_a_dark_wall_and_not_across_the_sky(self):
        # Execute the installed expression from the choice of the large drops on, after the existing fall, flash and roof mask.
        code = self.particles.RAIN_CODE
        tail = translate(code[code.index("float heavy"):code.index("return SourceAlpha * body;")], False, False)

        def drop(source, gap, core=1., flash=1., eave=0., seed=.02, away=1500.):
            v = dict(HLSL, pow=np.power, step=lambda edge, x: float(x >= edge), SourceAlpha=source,
                     BackdropZ=away + gap, DropZ=away, core=core, flash=flash,
                     Eave=eave, DropSeed=seed, DropLight=1., body=1.)
            run(tail, v)
            return v["SourceAlpha"]*v["body"], v["DropLight"]

        small = .5                                                         # frac(.5*5.37 + .11) is above the choice
        for gap in (0., 200., 1800., 18000.):
            self.assertEqual(drop(0., gap)[0], 0.)                         # clipped under a roof
            self.assertLessEqual(drop(1., gap)[0], 1.)
        self.assertGreater(drop(.15, 200)[0], 2*.15)
        self.assertLess(drop(.15, 200, seed=small)[0], .3*drop(.15, 200)[0])
        self.assertGreater(drop(.15, 200)[0], drop(.15, 200, core=0.)[0])
        self.assertGreater(drop(.15, 200)[0], drop(.15, 1800)[0])
        self.assertGreater(drop(.15, 1800)[0], drop(.15, 3000)[0])
        self.assertLess(drop(.15, 18000)[0], .01)                          # sky
        self.assertLess(drop(.15, 200, away=400.)[0], .6*drop(.15, 200)[0])   # no needle across the lens
        self.assertGreater(drop(.15, 200, eave=1., seed=small)[0], drop(.15, 200)[0])
        self.assertGreater(drop(.15, 200)[1], drop(.15, 200, flash=0.)[1])
        self.assertGreater(drop(.15, 200, flash=0., eave=1.)[1], drop(.15, 200, flash=0.)[1])
        self.assertLessEqual(drop(.15, 200, eave=1.)[1], .56 + 1e-9)       # night: the drop's own light is fixed

        chosen = np.mean([drop(.15, 200, seed=s)[0] > .2 for s in np.linspace(0., 1., 2000, endpoint=False)])
        self.assertAlmostEqual(chosen, 1/3, delta=.06)

    def test_a_graph_without_the_eave_line_gains_it_once(self):
        p = self.particles
        p.weather_material()
        glint = self._glint_node()
        links = glint.values["connections"]
        eave = links.pop("Eave")[0]
        glint.values["inputs"] = glint.values["inputs"][:-1]
        glint.values["code"] = "old recipe"
        for node in (eave, eave.values["connections"]["Roof"][0], *p.rain_switches(self.nodes)):
            self.nodes.remove(node)
        self.outputs[self.opacity] = (glint, "")
        self.outputs[self.emission] = (glint, "DropLight")
        kept, count = dict(links), len(self.nodes)
        p.weather_material()
        self.assertEqual({k: v for k, v in links.items() if k != "Eave"}, kept)
        self.assertEqual(glint.values["code"], p.RAIN_CODE)
        self.assertEqual(len(self.nodes), count + 4)
        sw_alpha, _ = self.outputs[self.opacity]
        sw_light, _ = self.outputs[self.emission]
        self.assertEqual(sw_alpha.values["connections"]["False"], (self.alpha, ""))
        self.assertEqual(sw_light.values["connections"]["False"], (self.light, "RGB"))
        p.weather_material()
        self.assertEqual(len(self.nodes), count + 4)

    def test_legacy_upgrade_preserves_named_upstream_output_pins(self):
        p = self.particles
        self.outputs[self.opacity] = (self.alpha, "AlphaOut")
        self.outputs[self.emission] = (self.light, "RGB")
        p.weather_material()
        glint = self._glint_node()
        for node in p.rain_switches(self.nodes):
            self.nodes.remove(node)
        self.outputs[self.opacity] = (glint, "")
        self.outputs[self.emission] = (glint, "DropLight")
        p.weather_material()
        sw_alpha, _ = self.outputs[self.opacity]
        sw_light, _ = self.outputs[self.emission]
        self.assertEqual(sw_alpha.values["connections"]["False"], (self.alpha, "AlphaOut"))
        self.assertEqual(sw_light.values["connections"]["False"], (self.light, "RGB"))

    def test_a_broken_eave_line_is_not_saved(self):
        p = self.particles
        p.weather_material()
        p.save.reset_mock()
        eave = self._glint_node().values["connections"]["Eave"][0]
        heights = eave.values["connections"]["Roof"][0]
        for node, change in ((eave, dict(code="return 1.0;")), (eave, dict(inputs=[])), (heights, dict(texture=Mock()))):
            with self.subTest(change=tuple(change)), patch.dict(node.values, change):
                with self.assertRaisesRegex(RuntimeError, "eave inputs"):
                    p.weather_material()
        p.save.assert_not_called()

    def test_old_or_damaged_graph_cannot_be_saved_again(self):
        p = self.particles
        p.weather_material()
        field = self._glint_node()
        p.save.reset_mock()
        p.edit.create_material_expression.reset_mock()
        links = field.values["connections"]
        for key in tuple(links):
            with self.subTest(missing=key), patch.dict(links):
                del links[key]
                with self.assertRaisesRegex(RuntimeError, "inputs|disconnected"):
                    p.weather_material()
        for a, b in (("SourceAlpha", "SourceLight"), ("DropZ", "BackdropZ"), ("DropAge", "DropSeed")):
            with self.subTest(swap=(a, b)), patch.dict(links, {a: links[b], b: links[a]}):
                with self.assertRaisesRegex(RuntimeError, "inputs|disconnected"):
                    p.weather_material()
        pins = field.values["inputs"]
        for wrong in (pins[:-1], pins + [pins[-1]], [*pins[:-1], Node(input_name="Other")]):
            with patch.dict(field.values, inputs=wrong), self.assertRaisesRegex(RuntimeError, "inputs"):
                p.weather_material()
        with patch.dict(links["BackdropZ"][0].values, upstream=[self.pixel]):
            with self.assertRaisesRegex(RuntimeError, "inputs"):
                p.weather_material()
        self.nodes.append(p.ue.MaterialExpressionSceneDepth())
        with self.assertRaisesRegex(RuntimeError, "inputs"):
            p.weather_material()
        self.nodes.pop()
        self.nodes.append(field)
        with self.assertRaisesRegex(RuntimeError, "Duplicated"):
            p.weather_material()
        p.edit.create_material_expression.assert_not_called()
        p.save.assert_not_called()

    def test_missing_physical_coverage_or_emission_never_wraps_the_graph(self):
        p = self.particles
        for root, link in ((self.alpha, self.fade), (self.alpha, self.nodes[2]), (self.nodes[0], self.nodes[1]),
                           (self.fade, self.pixel), (self.fade, self.gate), (self.fade, self.age),
                           (self.light, self.boost), (self.light, self.seed)):
            with self.subTest(node=link), patch.dict(root.values):
                root.values["upstream"] = [n for n in root.values["upstream"] if n is not link]
                with self.assertRaisesRegex(RuntimeError, "source inputs"):
                    p.weather_material()
        p.edit.create_material_expression.assert_not_called()
        p.save.assert_not_called()

    def test_failed_output_does_not_save(self):
        p = self.particles
        p.edit.connect_material_property.side_effect = lambda *args: False
        with self.assertRaisesRegex(RuntimeError, "connect rain outputs"):
            p.weather_material()
        p.save.assert_not_called()

    def test_post_compile_disconnect_is_detected_before_save(self):
        p = self.particles

        def disconnect(master):
            del self._glint_node().values["connections"]["BackdropZ"]

        p.edit.recompile_material.side_effect = disconnect
        with self.assertRaisesRegex(RuntimeError, "inputs"):
            p.weather_material()
        p.save.assert_not_called()

    def test_code_change_reuses_both_connections_and_saves_once(self):
        p = self.particles
        p.weather_material()
        glint = self._glint_node()
        sw_light = self.outputs[self.emission][0]
        count = len(self.nodes)
        p.exists.return_value = True
        p.load.side_effect = lambda path: self.master if path.endswith("M_CityWeatherSprites") else self.roof
        p.save.reset_mock()
        p.edit.recompile_material.reset_mock()
        p.edit.connect_material_expressions.reset_mock()
        p.edit.connect_material_property.reset_mock()
        p.RAIN_CODE += "\n// changed recipe"
        p.weather_material()
        p.weather_material()
        self.assertEqual(glint.values["code"], p.RAIN_CODE)
        self.assertEqual(len(self.nodes), count)
        self.assertEqual(self.outputs[self.emission], (sw_light, ""))
        p.edit.connect_material_expressions.assert_not_called()
        p.edit.connect_material_property.assert_not_called()
        p.edit.recompile_material.assert_called_once_with(self.master)
        p.save.assert_called_once_with(self.master)

    def test_missing_rain_gate_or_failed_pin_never_saves(self):
        p = self.particles
        self.nodes.remove(self.gate)
        with self.assertRaisesRegex(RuntimeError, "UseRainMPC"):
            p.weather_material()
        self.nodes.append(self.gate)
        p.edit.connect_material_expressions.side_effect = lambda *args: args[-1] != "DropAge"
        with self.assertRaisesRegex(RuntimeError, "DropAge"):
            p.weather_material()
        p.save.assert_not_called()

    def test_cached_glint_rejects_lost_output_and_wrong_snow_gate(self):
        p = self.particles
        p.weather_material()
        p.save.reset_mock()
        field = self._glint_node()
        sw_alpha = self.outputs[self.opacity][0]
        sw_light = self.outputs[self.emission][0]
        self.outputs[self.emission] = (sw_alpha, "")
        with self.assertRaisesRegex(RuntimeError, "disconnected"):
            p.weather_material()
        self.outputs[self.emission] = (sw_light, "")
        with patch.dict(sw_alpha.values, default_value=True):
            with self.assertRaisesRegex(RuntimeError, "disconnected"):
                p.weather_material()
        self.assertFalse(p.rain_glint(self.master, self.nodes, verify=True))
        with patch.dict(field.values, additional_outputs=[]):
            with self.assertRaisesRegex(RuntimeError, "outputs"):
                p.weather_material()
        field.values["connections"]["UseRain"] = (Scalar(parameter_name="UseSnowMPC"), "")
        with self.assertRaisesRegex(RuntimeError, "inputs"):
            p.weather_material()
        p.save.assert_not_called()

    def test_existing_rain_and_snow_instances_are_reparented_on_recipe_change(self):
        p = self.particles
        p.LEAVES, p.WISPS, p.SPLASH = {}, {}, {}
        p.weather_material = Mock(return_value=self.master)
        p.exists.return_value = True
        local = {f"{p.FALLBACKS}/MI_City{name}": Node(parent="legacy") for name in (*p.FALLING, *p.AMBIENT)}
        p.load.side_effect = lambda path: local.get(path, Mock())
        p.edit.set_material_instance_parent.side_effect = lambda m, parent: m.set_editor_property("parent", parent)
        p.edit.set_material_instance_scalar_parameter_value.side_effect = Node.set_editor_property
        p.edit.get_material_instance_scalar_parameter_value.side_effect = Node.get_editor_property
        p.edit.set_material_instance_static_switch_parameter_value.side_effect = Node.set_editor_property
        p.edit.get_material_instance_static_switch_parameter_value.side_effect = Node.get_editor_property
        p.build_all()
        self.assertEqual(p.edit.update_material_instance.call_count, 5)
        for name, instance in local.items():
            self.assertIs(instance.values["parent"], self.master)
            self.assertEqual(instance.values[p.RAIN_SWITCH_PARAM], name.endswith("RainPrecipitation"))
        p.assets.duplicate_asset.assert_not_called()

    def test_weather_material_clears_unused_niagara_ribbon_usage(self):
        p = self.particles
        self.master.get_editor_property.side_effect = lambda key: True if key == "used_with_niagara_ribbons" else None
        p.weather_material()
        self.master.set_editor_property.assert_any_call("used_with_niagara_ribbons", False)
        p.save.assert_called_once_with(self.master)

    def test_rain_uses_rain_only_and_ambient_reuses_city_weather_sprites(self):
        p = self.particles
        self.assertEqual(p.FALLING["RainPrecipitation"][0], "RainOnly")
        self.assertIsNone(p.FALLING["RainPrecipitation"][3])
        self.assertEqual(set(p.AMBIENT), {"ValleyMist", "SunlitMotes", "Fireflies"})

    def test_splash_material_retargets_shelter_mask_and_skips_rain_glint(self):
        p = self.particles
        splash_master = Mock()
        splash_master.get_path_name.return_value = "/Game/Shuangjin/Engine/M_CityRainSplashRipple"
        splash_master.get_editor_property.side_effect = lambda key: True if key == "used_with_niagara_ribbons" else None
        p.assets.duplicate_asset.return_value = splash_master
        self.assertIs(p.splash_material(), splash_master)
        p.assets.duplicate_asset.assert_called_once_with(
            p.VFX + "M_VFX_RainSplashRipple", p.FALLBACKS + "/M_CityRainSplashRipple")
        p.load.assert_called_once_with("/Game/Shuangjin/Textures/T_SJ_Shelter")
        tap, uv, exposure = self.nodes[:3]
        self.assertIs(tap.values["texture"], self.roof)
        self.assertIn("P.xy / 60000.0 + .5", uv.values["code"])
        self.assertIn("P.z - DryMask.r", exposure.values["code"])
        self.assertEqual(self.original[2].values["code"], "DryMask.gb")
        splash_master.set_editor_property.assert_any_call("used_with_niagara_ribbons", False)
        p.edit.create_material_expression.assert_not_called()
        p.edit.recompile_material.assert_called_once_with(splash_master)
        p.save.assert_called_once_with(splash_master)
        # Second call with already-retargeted asset is a no-op (no extra recompile or save).
        splash_master.get_editor_property.side_effect = lambda key: False if key == "used_with_niagara_ribbons" else None
        p.exists.return_value = True
        p.load.side_effect = [self.roof, splash_master]
        p.splash_material()
        p.edit.recompile_material.assert_called_once_with(splash_master)
        p.save.assert_called_once_with(splash_master)

    def test_splash_material_rejects_uncompiled_shader(self):
        p = self.particles
        p.edit.get_statistics.return_value.num_pixel_shader_instructions = 0
        with self.assertRaisesRegex(RuntimeError, "no compiled shader"):
            p.splash_material()
        p.save.assert_not_called()

    def test_build_all_builds_city_splash_with_reparented_ripple_instance(self):
        p = self.particles
        p.FALLING, p.AMBIENT, p.LEAVES, p.WISPS = {}, {}, {}, {}
        p.weather_material = Mock(return_value=self.master)
        splash_master = Mock()
        splash_master.get_path_name.return_value = "/Game/Shuangjin/Engine/M_CityRainSplashRipple"
        p.splash_material = Mock(return_value=splash_master)
        ripple_mi = Node(parent="legacy")
        p.assets.duplicate_asset.return_value = ripple_mi
        p.edit.set_material_instance_parent.side_effect = lambda m, parent: m.set_editor_property("parent", parent)
        built_system = Mock()
        p.ue.MurimVfxBuilderLibrary.build_weather_niagara_system.return_value = built_system
        out = p.build_all()
        self.assertIs(out["Splash"], built_system)
        self.assertIs(ripple_mi.values["parent"], splash_master)
        p.assets.duplicate_asset.assert_called_once_with(
            p.VFX + "MI_VFX_RainRipple", p.FALLBACKS + "/MI_CityRainRipple")
        p.ue.MurimVfxBuilderLibrary.build_weather_niagara_system.assert_called_once_with(
            p.FALLBACKS + "/NS_CitySplash", "SJ_Splash", ripple_mi, None, 96)


if __name__ == "__main__":
    unittest.main()
