"""Check the real game shader expressions and the chart table without starting Unreal."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock

from tools.shuangjin.residents import garment_charts
from tools.ue_import import check_fits, resident_hair, resident_wardrobe as wardrobe


class Wardrobe(unittest.TestCase):
    def test_linen_and_distinct_garment_parts(self):
        self.assertEqual(garment_charts.role(11, "Right neckband"), "keep")
        self.assertEqual(garment_charts.role(11, "Vent lining right"), "trim")
        self.assertEqual(garment_charts.role(11, "Coat collar"), "keep")
        self.assertEqual(garment_charts.role(11, "Padded coat body"), "main")
        self.assertEqual(garment_charts.role(11, "Coat front right"), "layer")
        self.assertEqual(garment_charts.role(4, "Under collar"), "keep")
        self.assertEqual(garment_charts.role(4, "Pine collar"), "trim")
        self.assertEqual(garment_charts.role(8, "Left turned cuff"), "keep")
        self.assertEqual(garment_charts.role(14, "Trouser leg_l"), "main")
        self.assertEqual(garment_charts.role(14, "Trouser leg_r"), "main")
        self.assertEqual(garment_charts.role(14, "Long apron"), "layer")
        self.assertEqual(garment_charts.role(14, "Right linen cuff"), "keep")
        self.assertEqual(garment_charts.role(14, "Coat skirt back left"), "layer")
        self.assertEqual(garment_charts.role(14, "Coat skirt back right"), "layer")
        self.assertEqual(garment_charts.role(14, "Coat skirt front left"), "main")
        self.assertEqual(garment_charts.role(18, "Ash collar"), "keep")
        self.assertEqual(garment_charts.role(17, "Work apron"), "layer")
        self.assertEqual(garment_charts.role(23, "Weather cape"), "layer")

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
        wardrobe.roots(g, None, None, None, None, None, None, None, None, None)
        wardrobe.tile(g, MagicMock(), None)
        wardrobe.card(g, MagicMock(), None)
        slots = {call.kwargs["primitive_data_index"]: call.args[0] for call in g.scalar.call_args_list
                 if call.kwargs.get("use_custom_primitive_data")}
        self.assertEqual(slots, wardrobe.CHANNELS)
        self.assertTrue(all(c.args[1] == 0 for c in g.scalar.call_args_list))

    @unittest.skipUnless(check_fits.compiler(), "Windows SDK shader compiler unavailable")
    def test_compiled_dye_protects_the_original_skin_eyes_hair_and_gear(self):
        g = MagicMock()
        wardrobe.body(g, {tag: MagicMock() for tag in ("D", "MSK", "ORM")}, None, None, None, None)
        body = g.code.call_args.args[2]
        self.assertEqual(list(resident_hair.BEDS), list(range(1, 25)))
        shader = [
            "float3 paint(float Model,float3 Msk,float Metal,float4 Cloth,float3 Chart,float Weather,float Wear) {",
            "float3 Original=.1, Rest=float3(0,0,160), Coat=float3(.03,.02,.01), Layer=.22, Trim=.04;", body, "}",
            "float3 locks(float Mode, float2 Atlas, float lockSpan, float id, float Model=1) {",
            "float tone=.06, shortLane=step(.758,Atlas.x), Share=.2, whisker=0, GreyBlend=0, LockGrey=0;",
            "float Tip=1, shade=1; float3 c=.07;", resident_hair.LOCK, "return c * shade; }",
            "float3 hair(float Mode, float id) { return locks(Mode, .25, 10, id); }",
            "float4 roots(float Model,float Mode,float3 Rest,float3 Orm,float3 DetailMSK,float3 DetailORM,"
            "float3 Raw=float3(0,0,1),float3 C=.156,float Hemp=0) {",
            "float3 Source=C,DetailD=C;", resident_hair.beds(), "}",
            "float4 band(float Hemp) {float3 orm=float3(.9,.85,0);",
            "return roots(3,1,float3(8.5,6.7,164.88),orm,0,orm,0,.26,Hemp);}",
            "float4 mender(float z,float Mode) {float3 orm=float3(165./255.,210./255.,0), mask=float3(.4,0,.6);",
            "return roots(19,Mode,float3(-2.35,13,z),orm,mask,orm,mask,float3(.30,.216,.1692));}",
            "float4 root(float model, float Mode, float3 pos) {float3 orm=float3(.41,.98,0);",
            "return roots(model,Mode,pos,orm,float3(0,0,1),orm);}",
            "float4 sampleRoot(float m,float mode,float3 pos,float3 col,float3 mask,float3 orm,float hemp=0) {",
            "return roots(m,mode,pos,orm,mask,orm,mask,col,hemp);}",
            "float4 brim(float3 pos,float hemp) { return sampleRoot(17,2,pos,float3(.072,.058,.048),",
            "float3(.13,0,.81),float3(.52,.84,0),hemp);}",
            "float3 rub(float Model, float Wear, float3 Rest) {",
            "float Reference=.045; float3 Old=.045, Weights=float3(1,0,0), Coat=.045, Layer=.085, Trim=.04;",
            wardrobe.DYE, "}",
            "float3 fray(float Model, float3 Rest) {", wardrobe.FRAY, "}",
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
            "linen": "all(paint(15,0,0,float4(158./255.,0,0,0),float3(1,0,0),0,0) == "
                     "paint(15,0,0,float4(1,0,0,0),float3(1,0,0),0,0))",
            "fade": "paint(4,0,0,1,1,0,2).g > paint(4,0,0,1,1,0,0).g",
            "locks": "all(hair(0,0)==.07) && hair(2,.9).r > hair(1,.9).r && hair(3,.9).g > hair(2,.9).g",
            "greys": "all(hair(3,0)==hair(3,1)) && locks(3,.25,1,0).g > locks(3,.25,1,1).g",
            "brows": "all(locks(0,.91,1,.1)==.07) && all(locks(1,.91,1,.1)==.07) "
                     "&& locks(2,.91,1,.1).r > .07 && locks(2,.91,1,.1).g < .07 && locks(3,.91,1,.1).g > .07",
            "old_brows": "locks(1,.91,1,.1,19).g < .05 && locks(0,.91,1,.1,19).g == .07",
            "salt": "locks(1,.25,1,0,14).g > locks(1,.25,1,0,3).g && locks(1,.25,1,0,3).g > hair(1,0).g",
            "undyed": "root(22,0,163).a == 0 && root(0,2,float3(1,1,166)).a == 0",
            "lid": "root(22,1,float3(3,9,163)).a == 0",
            "brow_paint": "root(14,1,float3(3,14,157)).r < .04 && root(14,1,float3(3,14,157)).r > .02 "
                          "&& root(14,2,float3(3,14,157)).r > .05 && root(14,3,float3(3,14,157)).r > .065",
            "brow19": "sampleRoot(19,1,float3(-7.6603,11.2284,155.4196),float3(.3653,.259,.2396),"
                      "float3(.6044,0,0),float3(.9765,.5852,0)).r < .14",
            "brow3": "sampleRoot(3,1,float3(-3.5599,17.8694,157.9644),float3(.1105,.0751,.0604),"
                     "float3(.506,0,.4375),float3(.9317,.6314,0)).r < .085",
            "brim_edge": "brim(float3(6.4,6.2,150.4),0).a > .9 && brim(float3(6.4,6.2,150.4),1).a < .08",
            "under_brim": "brim(float3(-6.4,6.1,147.2),1).a > .9",
            "under_hat": "sampleRoot(17,2,float3(-3.9,9.05,153.9),float3(.014,.011,.009),"
                         "float3(0,0,1),float3(.37,.71,0)).a > .95",
            "peak22": "sampleRoot(22,2,float3(.00219,10.06104,169.56828),float3(.09108,.06769,.05194),"
                      "float3(.00525,0,.41228),float3(.99608,.70053,0)).a > .7",
            "below_brow": "root(14,1,float3(3,14,155)).r == .156",
            "brow_rim": "sampleRoot(14,1,float3(5.3,12.84,156.78),float3(.24,.163,.129),"
                        "float3(.85,0,0),float3(.92,.54,0)).r < .075",
            "brow_skin": "sampleRoot(14,1,float3(5.3,12.84,156.78),float3(.24,.128,.083),"
                         "float3(.85,0,0),float3(.92,.54,0)).r == .24",
            "band": "band(0).r < .05 && band(.01).r == .26 && band(1).a == 0",
            "chin": "mender(141,1).r < .17 && mender(141,1).r > .11 && mender(141,2).r > mender(141,1).r",
            "lip": "mender(144,1).r == .30 && mender(141,0).r == .30",
            "temple": "root(22,1,float3(8,7,163)).r < .01 && root(22,2,float3(8,7,163)).r > .04",
            "nape": "root(19,3,float3(0,-2,148)).a == 1",
            "veto": "roots(22,1,float3(8,7,163),float3(.41,.98,0),0,0).a == 0",
            "metal": "roots(22,1,float3(8,7,163),float3(.41,.98,0),float3(0,0,1),1).a == 0",
            "sleeve": "rub(5,3,float3(47,0,135)).r > rub(5,0,float3(47,0,135)).r",
            "back": "rub(5,3,float3(14,0,97)).r == rub(5,0,float3(14,0,97)).r",
            "belt": "rub(7,3,float3(14,0,97)).r > rub(7,0,float3(14,0,97)).r",
            "plain": "all(panel(0,1,0)==0)",
            "trousers": "panel(1,1,float2(2.44491,-2.97676)).g==1",
            "cuff": "panel(1,1,float2(-1.06192,0)).b==1",
            "leather": "all(panel(1,7,0)==0)",
            "prop": "all(panel(1,1,float2(.07,-.07))==0)",
            "reed": "all(panel(2,1,.23)==0)",
            "straw": "all(fray(2,140)==0) && fray(2,43).r==1",
            "sling": "all(fray(8,89)==0) && fray(8,55).b==1",
            "cape": "fray(23,123).g==1 && fray(23,85).g==1 && all(fray(0,125)==0)",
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
