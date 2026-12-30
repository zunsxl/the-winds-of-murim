"""Check the real game shader expressions and the chart table without starting Unreal."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock

from tools.shuangjin.residents import garment_charts
from tools.ue_import import check_fits, resident_wardrobe as wardrobe


class Wardrobe(unittest.TestCase):
    def test_cloth_slots_and_disjoint_chart_offsets(self):
        self.assertEqual(wardrobe.SLOTS[1:7], garment_charts.FABRICS)
        charts = json.loads(wardrobe.CHARTS.read_text(encoding="utf8"))
        self.assertEqual(list(map(int, charts)), list(range(1, 25)))
        for person, slots in charts.items():
            for slot, groups in slots.items():
                self.assertIn(slot, garment_charts.FABRICS)
                self.assertFalse(groups.keys() - {"main", "layer", "trim", "keep"})
                coords = [(c, role) for role, pairs in groups.items() for c in pairs]
                for (u, v), role in coords:
                    self.assertTrue(all(other == role or max(abs(u - x), abs(v - y)) >= .002
                                        for (x, y), other in coords), (person, slot, role))

    def test_slots_after_exposure_lids_and_level(self):
        self.assertEqual(tuple(wardrobe.CHANNELS), tuple(range(3, 17)))
        g = MagicMock()
        wardrobe.body(g, {tag: MagicMock() for tag in ("D", "MSK", "ORM")}, None, None, None, None)
        wardrobe.locks(g, None, None, None)
        wardrobe.tile(g, MagicMock(), None)
        slots = {call.kwargs["primitive_data_index"]: call.args[0] for call in g.scalar.call_args_list
                 if call.kwargs.get("use_custom_primitive_data")}
        self.assertEqual(slots, wardrobe.CHANNELS)
        self.assertTrue(all(c.args[1] == 0 for c in g.scalar.call_args_list))

    @unittest.skipUnless(check_fits.compiler(), "Windows SDK shader compiler unavailable")
    def test_compiled_dye_protects_the_original_skin_eyes_hair_and_gear(self):
        g = MagicMock()
        wardrobe.body(g, {tag: MagicMock() for tag in ("D", "MSK", "ORM")}, None, None, None, None)
        body = g.code.call_args.args[2]
        wardrobe.locks(g, None, None, None)
        locks, grey, ash = (call.args[2] for call in g.code.call_args_list[-3:])
        shader = [
            "float3 paint(float Model,float3 Msk,float Metal,float4 Cloth,float3 Chart,float Weather,float Wear) {",
            "float3 Original=.1, Rest=float3(0,0,160), Coat=float3(.03,.02,.01), Layer=.22, Trim=.04;", body, "}",
            "float3 hair(float Mode) {float3 Dye=.07;", locks, "}",
            "float silver(float Mode) {float Share=.2;", grey, "}",
            "float ashen(float Mode) {float Ash=.8;", ash, "}",
            "float3 panel(float Model,float Slot,float2 delta) {float2 Main=float2(.1,.9), Detail=Main+delta; float3 Rest=80;",
            wardrobe.panel_code(json.loads(wardrobe.CHARTS.read_text(encoding="utf8"))), "}",
        ]
        probes = {
            "original": "paint(0,0,0,1,1,2,3).r == .1",
            "skin": "paint(4,float3(1,0,0),0,1,1,0,0).r == .1",
            "weather": "paint(4,float3(1,0,0),0,1,1,2,0).r < .1",
            "eye": "paint(4,float3(0,1,0),0,1,1,2,1).r == .1",
            "hair": "paint(4,float3(0,0,1),0,1,1,-2,2).r == .1",
            "gear": "paint(4,0,1,1,1,0,3).r == .1",
            "hide": "paint(4,0,0,float4(0,0,1,0),1,0,3).r == .1",
            "bare": "paint(4,0,0,1,0,2,2).r == .1",
            "coat": "paint(4,0,0,1,float3(1,0,0),0,0).r < .1",
            "layer": "paint(4,0,0,1,float3(0,1,0),0,0).r > .1",
            "fade": "paint(4,0,0,1,1,0,2).g > paint(4,0,0,1,1,0,0).g",
            "locks": "all(hair(0)==.07) && hair(2).r > hair(1).r && silver(3) > silver(2) && ashen(0) > ashen(2)",
            "plain": "all(panel(0,1,0)==0)",
            "trousers": "panel(1,1,float2(2.44491,-2.97676)).g==1",
            "cuff": "panel(1,1,float2(-1.06192,0)).b==1",
            "leather": "all(panel(1,7,0)==0)",
            "prop": "all(panel(1,1,float2(.07,-.07))==0)",
            "reed": "all(panel(2,1,.23)==0)",
        }
        for name, expr in probes.items():
            shader.append(f"export float check_{name}() {{ return {expr} ? 1 : 0; }}")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wardrobe.hlsl"
            path.write_text("\n".join(shader), encoding="utf8")
            run = subprocess.run([check_fits.compiler(), "-T", "lib_6_3", "-O3", "-Fo", path.with_suffix(".o"),
                                  "-Fc", path.with_suffix(".asm"), path], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            listing = path.with_suffix(".asm").read_text(encoding="utf8")
        values = re.findall(r"define float [^\n]*?check_(\w+)[^\n]*\n\s*ret float (\S+)", listing)
        self.assertEqual({name: float(value) for name, value in values}, dict.fromkeys(probes, 1.))


if __name__ == "__main__":
    unittest.main()
