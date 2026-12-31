"""Check the real game shader expressions and the chart table without starting Unreal."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock

import numpy as np

from tools.dcc.shuangjin_r2 import surface_palette
from tools.shuangjin.population import looks
from tools.shuangjin.residents import garment_charts
from tools.ue_import import check_fits, resident_hair, resident_wardrobe as wardrobe


class Wardrobe(unittest.TestCase):
    def test_linen_and_distinct_garment_parts(self):
        self.assertEqual(garment_charts.role(2, "Tunic front right"), "main")
        self.assertEqual(garment_charts.role(2, "Madder knot tail 1"), "trim")
        self.assertEqual(garment_charts.role(2, "cuff hem l"), "keep")
        self.assertEqual(garment_charts.role(6, "Oilcloth apron"), "keep")
        self.assertEqual(garment_charts.role(9, "Oxblood sash"), "keep")
        for piece in ("Coat front", "Coat back", "Coat side left", "Coat side right"):
            self.assertEqual(garment_charts.role(9, piece), "layer")
            self.assertEqual(garment_charts.role(9, piece + " border"), "trim")
        for piece in ("Coat front pleat", "Coat back pleat"):
            self.assertEqual(garment_charts.role(9, piece), "layer")
        self.assertEqual(garment_charts.role(11, "Right neckband"), "keep")
        self.assertEqual(garment_charts.role(11, "Vent lining right"), "trim")
        self.assertEqual(garment_charts.role(11, "Coat collar"), "keep")
        self.assertEqual(garment_charts.role(11, "Padded coat body"), "main")
        for part in ("front", "back", "side"):
            for side in ("left", "right"):
                self.assertEqual(garment_charts.role(11, f"Coat {part} {side}"), "layer")
        self.assertEqual(garment_charts.role(4, "Under collar"), "keep")
        self.assertEqual(garment_charts.role(4, "Pine collar"), "trim")
        self.assertEqual(garment_charts.role(8, "Left turned cuff"), "keep")
        self.assertEqual(garment_charts.role(14, "Trouser leg_l"), "main")
        self.assertEqual(garment_charts.role(14, "Trouser leg_r"), "main")
        self.assertEqual(garment_charts.role(14, "Long apron"), "layer")
        self.assertEqual(garment_charts.role(14, "Right linen cuff"), "keep")
        self.assertEqual(garment_charts.role(14, "Coat skirt back left"), "main")
        self.assertEqual(garment_charts.role(14, "Coat skirt back right"), "main")
        self.assertEqual(garment_charts.role(14, "Coat skirt front left"), "main")
        for part in ("Coat front left", "Coat front right", "Coat back left", "Coat back right"):
            self.assertEqual(garment_charts.role(15, part), "layer")
        self.assertEqual(garment_charts.role(15, "Sash knot"), "trim")
        self.assertEqual(garment_charts.role(15, "Right wrap top"), "keep")
        self.assertEqual(garment_charts.role(15, "Left sleeve end"), "main")
        self.assertEqual(garment_charts.role(18, "Ash collar"), "keep")
        self.assertEqual(garment_charts.role(17, "Work apron"), "layer")
        self.assertEqual(garment_charts.role(23, "Weather cape"), "layer")
        self.assertEqual(garment_charts.role(24, "Under coat body"), "main")
        self.assertEqual(garment_charts.role(24, "Under coat front fold"), "layer")
        for panel in ("left front", "left back", "right front", "right back"):
            self.assertEqual(garment_charts.role(24, "Coat " + panel), "main")
            self.assertEqual(garment_charts.role(24, "Under coat " + panel), "layer")

    def test_cloth_slots_and_disjoint_chart_offsets(self):
        self.assertEqual(wardrobe.SLOTS[1:7], garment_charts.FABRICS)
        charts = json.loads(wardrobe.CHARTS.read_text(encoding="utf8"))
        self.assertEqual(list(map(int, charts)), list(range(1, 25)))
        self.assertEqual(len(charts["9"]["Linen"]["layer"]), 6)  # four panels and two pleats
        self.assertEqual(len(charts["24"]["Hemp"]["layer"]), 9)  # two legs, mantle and edge, four panels and fold
        sewing = {person: slots["Rope"] for person, slots in charts.items() if "Rope" in slots}
        self.assertEqual(sewing, {"18": {"main": [[5.80087, -4.37455], [6.79497, -.31974]]}})
        for person, slots in charts.items():
            for slot, groups in slots.items():
                self.assertIn(slot, (*garment_charts.FABRICS, "Rope"))
                self.assertFalse(groups.keys() - {"main", "layer", "trim", "keep"})
                coords = [(c, role) for role, pairs in groups.items() for c in pairs]
                for (u, v), role in coords:
                    self.assertTrue(all(other == role or max(abs(u - x), abs(v - y)) >= .002
                                        for (x, y), other in coords), (person, slot, role))

    def test_slots_after_exposure_lids_level_and_movement(self):
        self.assertEqual(tuple(wardrobe.CHANNELS), tuple(range(12, 26)))
        self.assertEqual(tuple(wardrobe.CHANNELS.values()), (
            "MainR", "MainG", "MainB", "LayerR", "LayerG", "LayerB", "TrimR", "TrimG", "TrimB",
            "HairTone", "Weathering", "ClothWear", "LightLoad", "LookModel"))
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
            "float3 paint(float Model,float3 Msk,float Metal,float4 Cloth,float3 Chart,float Weather,float Wear,"
            "float3 Rest=float3(0,0,160)) {",
            "float3 Original=.1, Coat=float3(.03,.02,.01), Layer=.22, Trim=.04;", body, "}",
            "float3 fold15(float3 pos,float3 mask=float3(0,0,2./255.),float model=15,float metal=0,float hide=0) {",
            "return paint(model,mask,metal,float4(0,0,hide,0),0,0,0,pos); }",
            "float3 locks(float Mode, float2 Atlas, float lockSpan, float id, float Model=1,"
            "float tone=.06, float Share=.2, float Tip=1, float depth=1, float along=1) {",
            "float3 Hrt=float3(along,id,1);",
            "float shortLane=step(3104./4096.,Atlas.x), whisker=shortLane*(1-step(.75,Atlas.y));",
            "float GreyBlend=0, LockGrey=0, shade=Tip*depth; float3 c=.07;",
            resident_hair.LOCK, "return c * shade; }",
            "float3 hair(float Mode, float id) { return locks(Mode, .25, 10, id); }",
            "float3 factor(float span,float id) {return locks(3,.25,span,id,5,.049,0);}",
            "float3 host(float span,float id) {return locks(3,.25,span,id,13,.054,0);}",
            "float3 inspector(float mode,float v,float tone,float share,float depth=1) {",
            "return locks(mode,float2(.91,v),10,.5,9,tone,share,.34,depth);}",
            "float4 roots(float Model,float Mode,float3 Rest,float3 Orm,float3 DetailMSK,float3 DetailORM,"
            "float3 Raw=float3(0,0,1),float3 C=.156,float Hemp=0,float3 fine=-1) {",
            "float3 Source=C,DetailD=fine.r<0 ? C : fine;", resident_hair.beds(), "}",
            "float4 band(float Hemp) {float3 orm=float3(.9,.85,0);",
            "return roots(3,1,float3(8.5,6.7,164.88),orm,0,orm,0,.26,Hemp);}",
            "float4 mender(float z,float Mode) {float3 orm=float3(165./255.,210./255.,0), mask=float3(.4,0,.6);",
            "return roots(19,Mode,float3(-2.35,13,z),orm,mask,orm,mask,float3(.30,.216,.1692));}",
            "float4 root(float model, float Mode, float3 pos) {float3 orm=float3(.41,.98,0);",
            "return roots(model,Mode,pos,orm,float3(0,0,1),orm);}",
            "float4 sampleRoot(float m,float mode,float3 pos,float3 col,float3 mask,float3 orm,float hemp=0) {",
            "return roots(m,mode,pos,orm,mask,orm,mask,col,hemp);}",
            # Staged FBX bind cm and linear atlas samples. Both the +X shipwright
            # tip and the -X weaver arch have nearly full skin red.
            "float4 tip3(float mode) {return sampleRoot(3,mode,float3(5.9,18.2096,157.857),"
            "float3(.777,.5454,.4462),float3(.9874,0,0),float3(.9647,.5647,0));}",
            "float4 arch5(float mode) {return sampleRoot(5,mode,float3(-3.0088,13.3541,149.1394),"
            "float3(.0942,.039,.02),float3(.8375,0,.1036),float3(.9725,.588,0));}",
            "float4 arch9(float mode) {return sampleRoot(9,mode,float3(-4.325,10.2731,170),"
            "float3(.0174,.0071,.0029),float3(.1569,0,.8431),float3(.9569,.594,0));}",
            "float4 arch11(float mode) {return sampleRoot(11,mode,float3(3,13.12964,167.7996),"
            "float3(.00372,.00183,.00095),float3(0,0,1),float3(.93373,.57126,0));}",
            "float4 arch12(float mode) {return sampleRoot(12,mode,float3(-6.15,8.14854,155.9629),"
            "float3(.04514,.01819,.00985),float3(1,0,0),float3(.96078,.56757,0));}",
            # LOD2 Body under the cap. Box-filter D/ORM at level 4 and half-size MSK at 3.
            "float4 edge11(float3 detail,float3 dye) {return roots(11,3,float3(-7.95,5.6441,167.6746),"
            "float3(.4956,.84814,0),detail,float3(.41176,.98039,0),float3(0,0,.74787),"
            "float3(.01283,.01281,.01163),0,dye);}",
            "float4 arch16(float mode) {return sampleRoot(16,mode,float3(-2.3809,11.7151,166.0284),"
            "float3(.0316,.0077,.0033),float3(.0144,0,.9856),float3(.8913,.5897,0));}",
            "float4 arch18(float3 col) {return sampleRoot(18,3,float3(3.4,9.342,147.8052),col,"
            "float3(.085,0,.915),float3(.9412,.6477,0));}",
            "float4 arch20(float mode) {return sampleRoot(20,mode,float3(-2.1506,13.2424,167.8498),"
            "float3(.0038,.001,.0008),float3(0,0,1),float3(.8863,.615,0));}",
            "float4 temple20(float mode) {return sampleRoot(20,mode,float3(-6.875,6.8729,167.5938),"
            "float3(.0219,.0131,.0178),float3(.0013,0,.916),float3(.748,.6071,0));}",
            "float4 arch23(float mode) {return sampleRoot(23,mode,float3(-3.6166,9.4773,164.7881),"
            "float3(.0224,.0059,.002),float3(1,0,0),float3(.9561,.5326,0));}",
            "float4 arch24(float mode) {return sampleRoot(24,mode,float3(3.25,9.1477,169.19),"
            "float3(.0084,.0048,.003),float3(.102,0,.898),float3(.9843,.6157,0));}",
            "float4 fringe14(float mode, float3 p) { return sampleRoot(14,mode,p,float3(.26343,.22308,.18673),"
            "float3(0,0,.53928),float3(.62419,.87966,0));}",
            "float4 brim(float3 pos,float hemp) { return sampleRoot(17,2,pos,float3(.072,.058,.048),",
            "float3(.13,0,.81),float3(.52,.84,0),hemp);}",
            "float3 rub(float Model, float Wear, float3 Rest, float3 Old=.045, float3 Coat=.045,"
            "float3 Weights=float3(1,0,0)) {",
            "float Reference=.045; float3 Layer=Coat, Trim=Coat;",
            wardrobe.DYE, "}",
            "float luminance(float3 c) {return dot(c,float3(.2126,.7152,.0722));}",
            "float3 fray(float Model, float3 Rest) {", wardrobe.FRAY, "}",
            "float3 corner(float Model,float Slot,float2 Main,float2 Detail,float3 Rest) {",
            wardrobe.panel_code(json.loads(wardrobe.CHARTS.read_text(encoding="utf8"))), "}",
            "float3 panel(float Model,float Slot,float2 delta) {",
            "    return corner(Model,Slot,float2(.1,.9),float2(.1,.9)+delta,80); }",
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
            # Shirt centre at (1525.25,954) on each delivered mesh.
            "fold15": "all(fold15(float3(-5.174,1.598,149.054)) == paint(15,0,0,1,float3(0,1,0),0,0))",
            "fold15_lod1": "fold15(float3(-5.172,1.562,149.096)).r > .1",
            "fold15_lod2": "fold15(float3(-5.171,1.562,149.126)).r > .1",
            "fold15_outside": "fold15(float3(-4.72,1.57,149.07)).r == .1",
            "fold15_original": "fold15(float3(-5.17,1.57,149.07),0,0).r == .1",
            "fold15_other": "fold15(float3(-5.17,1.57,149.07),0,14).r == .1",
            "fold15_skin": "fold15(float3(-5.17,1.57,149.07),float3(.01,0,0)).r == .1",
            "fold15_eye": "fold15(float3(-5.17,1.57,149.07),float3(0,.01,0)).r == .1",
            "fold15_hair": "fold15(float3(-5.17,1.57,149.07),float3(0,0,.02)).r == .1",
            "fold15_metal": "fold15(float3(-5.17,1.57,149.07),0,15,1).r == .1",
            "fold15_hide": "fold15(float3(-5.17,1.57,149.07),0,15,0,1).r == .1",
            "linen": "all(paint(15,0,0,float4(158./255.,0,0,0),float3(1,0,0),0,0) == "
                     "paint(15,0,0,float4(1,0,0,0),float3(1,0,0),0,0))",
            "fade": "paint(4,0,0,1,1,0,2).g > paint(4,0,0,1,1,0,0).g",
            "locks": "all(hair(0,0)==.07) && hair(2,.9).r > hair(1,.9).r && hair(3,.9).g > hair(2,.9).g",
            "greys": "all(hair(3,0)==hair(3,1)) && locks(3,.25,1,0).g > locks(3,.25,1,1).g",
            "factor_silver": "factor(10,0).g > .18 && factor(10,0).g < .23 && factor(10,0).b > factor(10,0).r "
                             "&& abs(factor(10,0).b-factor(10,0).r) < .004 "
                             "&& all(factor(10,0)==factor(10,1)) && factor(1,.9).g < factor(10,.9).g",
            # 05 LOD0 dark strand and LOD1 silver strand, using HRT.rg at the triangle centres.
            "factor_root": "locks(3,float2(.099121,.154078),1,.817647,5,.044601,0,1,1,.096078).g < .04 "
                           "&& locks(3,float2(.17334,.075997),1,.076471,5,.062854,0,1,1,.02549).g > .37",
            "factor_root_mip": "all(locks(3,.25,10,0,5,.050045,0,1,1,.078431)=="
                               "locks(3,.25,10,1,5,.050045,0,1,1,.078431)) "
                               "&& locks(3,.25,10,.5,5,.050045,0,1,1,.078431).g < .85*factor(10,.5).g",
            "factor_bed": "sampleRoot(5,3,float3(6.9495,7.5342,148.8061),float3(.0088,.0088,.0082),"
                          "float3(0,0,1),float3(.4118,.9804,0)).g > .07",
            "host_silver": "host(10,0).g > .17 && host(10,0).g < .24 && all(host(10,0)==host(10,1)) "
                           "&& host(1,.1).g > host(10,.1).g && host(1,.9).g < host(10,.9).g",
            "host_bed": "sampleRoot(13,3,float3(6.05,3.687,156.3829),float3(.004,.004,.0037),"
                        "float3(0,0,1),float3(.4118,.9804,0)).g > .07",
            "mender_silver": "locks(3,float2(.9,.3),10,.5,19,.764,0).g > .27",
            "inspector_lip": "inspector(3,.62,.097,.036).g > inspector(3,.25,.143,.067).g "
                             "&& inspector(3,.62,.097,.036,.7).g < inspector(3,.62,.097,.036).g",
            "inspector_cards": "inspector(1,.91,.075,.019).r < .02 && inspector(3,.91,.075,.019).g > .09 "
                               "&& inspector(3,.91,.075,.019).g < inspector(3,.62,.097,.036).g",
            "weaver_cards": "locks(3,.91,1,.5,18,.08,.05).g > .32 && locks(3,.91,1,.5,18,.08,.05).g < .44",
            # Brow lane, median vertex dye and mean grey share on each fitted mesh.
            "weaver_ends": "locks(3,.995,1,.5,18,.08,.05).g < .9*locks(3,.91,1,.5,18,.08,.05).g "
                           "&& locks(3,.995,1,.5,18,.08,.05).r > locks(3,.995,1,.5,18,.08,.05).g",
            "shipwright_cards": "locks(3,.91,1,.5,3,.171,.393).g > .25 && locks(2,.91,1,.5,3,.171,.393).b < .04",
            "factor_cards": "locks(3,.91,1,.5,5,.094,0).g > .21 && locks(3,.91,1,.5,5,.094,0).b > .24",
            "grey_cards": "locks(3,float2(.85856,.90305),1,.5,1,.05637,0).g > .23 "
                          "&& locks(3,float2(.91911,.93061),1,.5,4,.06995,0).g > .23 "
                          "&& locks(3,float2(.77816,.95817),1,.5,21,.06788,0).g > .22",
            "scholar_brow": "locks(3,float2(.85856,.95817),1,.5,10,.07577,0).g < .14 "
                            "&& sampleRoot(10,3,float3(-2.9,9.57783,152.5898),float3(.05768,.02639,.01438),"
                            "float3(.91079,0,.00735),float3(.96438,.54553,0)).g == .02639",
            "constable_cards": "locks(2,float2(.8387,.90305),1,.5,11,.03421,0).r > .13 "
                               "&& locks(3,float2(.77816,.95817),1,.5,11,.02575,0).g > .19 "
                               "&& all(locks(1,.91,1,.5,11,.02575,0)==.07)",
            "constable_temple": "locks(3,float2(.80794,.64508),10,.5,11,.04917,0).g > .26 "
                                "&& locks(3,float2(.77816,.70670),10,.5,11,.04810,0).g > .26",
            "constable_nape": "locks(3,float2(.89925,.83317),10,.5,11,.04099,0).g < .17 "
                              "&& locks(3,float2(.30957,.84809),10,.5,11,.03965,0).g < .17",
            "broker_cards": "locks(1,float2(.85856,.90305),1,.5,12,.10052,.04104).r < .022 "
                            "&& locks(1,float2(.91911,.95817),1,.5,12,.09644,.09758).g < .019 "
                            "&& all(locks(0,.91,1,.5,12,.1007,.11304)==.07)",
            "host_cards": "locks(3,.91,1,.5,13,.079,0).g > .20 && locks(3,.91,1,.5,13,.079,0).g < .28",
            "escort_cards": "locks(3,.91,1,.5,16,.049,0).g > .20 && locks(2,.91,1,.5,16,.049,0).r > .12 "
                            "&& locks(3,.91,1,.5,16,.049,0,1,.65).g < .75*locks(3,.91,1,.5,16,.049,0).g",
            "carrier_bun": "locks(3,.25,10,.5,20,.048,0).g > .18 && locks(3,.25,1,.9,20,.048,0).g < .11 "
                           "&& all(locks(3,.25,10,0,20,.048,0)==locks(3,.25,10,1,20,.048,0))",
            "carrier_cards": "locks(3,.91,1,.5,20,.035,0).g > .19 && locks(2,.91,1,.5,20,.035,0).r > .12",
            "keeper_side": "locks(3,.25,10,.5,23,.059,0).g > .15 && locks(3,.25,10,.5,23,.059,0).g < .20",
            "keeper_cards": "locks(1,.91,1,.5,23,.073,0).r < .023 && locks(3,.91,1,.5,23,.073,0).g > .18",
            "watchman_cards": "locks(3,.91,1,.5,24,.053,.03).g > .21 && locks(2,.91,1,.5,24,.053,.03).r > .12 "
                              "&& all(locks(1,.91,1,.5,24,.053,.03)==.07)",
            "watchman_head": "locks(3,.25,10,.5,24,.035,.03).g > .17 && locks(3,float2(.9,.61),10,.5,24,.033,.03).g > .17 "
                             "&& locks(3,float2(.9,.61),10,.5,24,.118,.03).g < .17",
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
            "tip3": "tip3(1).r < .32 && tip3(1).r < tip3(2).r && tip3(2).r < .47 && tip3(1).a == 0 "
                    "&& all(tip3(0) == float4(.777,.5454,.4462,0)) && all(tip3(3) == tip3(0))",
            "tip3_lod1": "sampleRoot(3,2,float3(6.35,18.0223,157.957),float3(.2704,.1723,.1411),"
                         "float3(.9815,0,0),float3(.9843,.6617,0)).g < .08",
            "tip3_lod2": "sampleRoot(3,1,float3(5.9,18.1505,157.857),float3(.4518,.2855,.2216),"
                         "float3(.9922,0,0),float3(.9524,.5827,0)).g < .10",
            "stroke3": "sampleRoot(3,1,float3(3.75,18.6839,157.007),float3(.9878,.5755,.4213),"
                       "float3(1,0,0),float3(.9608,.6427,0)).g < .29",
            "stroke3_chestnut": "sampleRoot(3,2,float3(4.30,18.6008,157.182),float3(.6659,.3931,.2897),"
                                "float3(1,0,0),float3(.937,.5722,0)).g < .26",
            "stroke3_skin": "sampleRoot(3,1,float3(3.75,18.6839,157.007),float3(.77,.345,.212),"
                            "float3(1,0,0),float3(.9608,.6427,0)).r == .77",
            "tip3_skin": "sampleRoot(3,1,float3(5.9,18.21,157.86),float3(.45,.23,.17),"
                         "float3(.99,0,0),float3(.96,.56,0)).r == .45",
            "tip3_band": "sampleRoot(3,1,float3(6.37,17.78,158.25),float3(.037,.0485,.0617),"
                         "0,float3(.8512,.9185,0)).r == .037",
            "tip3_lower": "sampleRoot(3,2,float3(6.8,17.7641,157.8),float3(.3134,.1915,.1584),"
                          "float3(.9872,0,0),float3(.9892,.655,0)).g < .08",
            "arch5": "arch5(3).g > .083 && arch5(3).a == 0 && all(arch5(0)==arch5(1)) && all(arch5(0)==arch5(2))",
            "arch5_lod2": "sampleRoot(5,3,float3(3.2412,13.0354,149.2227),float3(.0504,.0236,.0135),"
                          "float3(.9651,0,0),float3(.9922,.5333,0)).g > .064",
            "arch5_lid": "sampleRoot(5,3,float3(2.9912,12.8374,147.8477),float3(.0472,.0185,.011),"
                         "float3(.3319,0,.6443),float3(.9725,.6107,0)).g == .0185",
            "arch9": "arch9(1).r < .01 && arch9(3).g > .03 && arch9(3).a == 0 && all(arch9(0)==arch9(2))",
            "arch11": "all(arch11(0)==arch11(1)) && arch11(2).r > .04 && arch11(2).r > 1.8*arch11(2).g "
                      "&& arch11(3).g > .037 && arch11(3).b > arch11(3).r && arch11(3).a == 0",
            "arch12": "arch12(1).r < .023 && arch12(1).g > .011 && arch12(1).a == 0 "
                      "&& all(arch12(0)==arch12(2)) && all(arch12(0)==arch12(3))",
            "arch12_lod1": "sampleRoot(12,1,float3(-.1,7.56817,155.7629),float3(.03076,.01165,.00724),"
                           "float3(.57043,0,.36922),float3(.98039,.60741,0)).r < .017",
            "arch12_lod2": "sampleRoot(12,1,float3(-6.25,8.07304,155.9379),float3(.02598,.01046,.00565),"
                           "float3(1,0,0),float3(.95686,.5543,0)).r < .016",
            "arch12_lid": "sampleRoot(12,1,float3(.35,7.3517,154.5879),float3(.0329,.0167,.0123),"
                          "float3(.0148,0,.9852),float3(.8694,.6063,0)).r == .0329",
            "arch12_skin": "sampleRoot(12,1,float3(-6.75,7.8575,155.8879),float3(.3485,.1573,.1026),"
                           "float3(1,0,0),float3(.9686,.5984,0)).r == .3485",
            "arch21_skin": "sampleRoot(21,3,float3(.95,10.60484,156.7202),float3(.20864,.07275,.03673),"
                           "float3(.8657,0,.03337),float3(.99608,.56767,0)).r == .20864",
            "temple1": "sampleRoot(1,3,float3(-7.15,7.05649,165.9601),float3(.00901,.00739,.00628),"
                       "float3(0,0,1),float3(.41176,.98039,0)).g > .09",
            "temple1_mip": "roots(1,3,float3(8.95,5.70298,166.4351),float3(.47147,.92266,0),float3(0,0,1),"
                           "float3(.41176,.98039,0),float3(.0072,0,.96574),float3(.01643,.01019,.00848),"
                           "0,float3(.0082,.00667,.00561)).a > .98",
            "throat1": "sampleRoot(1,3,float3(2.28614,11.23053,151.96458),float3(.02161,.0088,.00511),"
                       "float3(1,0,.05752),float3(.67059,.63889,0)).r == .02161",
            "bridge1": "sampleRoot(1,3,float3(-.625,14.6358,166.3601),float3(.178,.0562,.0274),"
                       "float3(.9841,0,.008),float3(.9175,.5873,0)).r == .178",
            "temple11": "sampleRoot(11,3,float3(6.95,6.56162,166.0996),float3(.01208,.01079,.01014),"
                        "float3(0,0,1),float3(.41176,.98039,0)).g > .10",
            "temple11_mip": "edge11(float3(0,0,1),float3(.01011,.00932,.00846)).g > .105 "
                            "&& edge11(float3(.5,0,.5),float3(.01011,.00932,.00846)).a == 0 "
                            "&& edge11(float3(0,0,1),float3(.17,.072,.045)).a < .05",
            "temple11_skin": "sampleRoot(11,3,float3(-7,6.27576,165.9996),float3(.07359,.04618,.03312),"
                             "float3(.33116,0,.66884),float3(.62117,.84181,0)).r == .07359",
            "cap11": "sampleRoot(11,3,float3(5.725,10.11094,169.0746),float3(.03467,.02071,.01663),"
                     "float3(0,0,1),float3(.83404,.62912,0)).r == .03467",
            "wrap1": "sampleRoot(1,3,float3(-4.8,12.5015,168.6101),float3(.08014,.0284,.01095),"
                     "float3(.27988,0,.60216),float3(.90196,.64899,0)).r == .08014",
            "temple9": "sampleRoot(9,3,float3(-7.9,3.0647,168),float3(.0144,.0098,.007),"
                       "float3(0,0,1),float3(.4118,.9804,0)).g > .055",
            "arch13": "sampleRoot(13,3,float3(-6,8.5855,155.81),float3(.022,.0117,.0084),"
                      "float3(.7152,0,.222),float3(.949,.5753,0)).g > .045",
            "arch13_lod2": "sampleRoot(13,3,float3(.5,10.0351,155.83),float3(.0785,.0312,.0152),"
                           "float3(1,0,0),float3(.9476,.5522,0)).g > .07",
            "arch13_lid": "sampleRoot(13,3,float3(.75,9.1407,154.38),float3(.1174,.0508,.0314),"
                          "float3(.999,0,.001),float3(.8765,.5916,0)).g == .0508",
            "arch16_inner": "all(arch16(1)==arch16(0)) && arch16(2).r > .049 && arch16(3).g > .045 && arch16(3).a == 0",
            "arch16_lod2": "sampleRoot(16,3,float3(4.6191,10.3185,167.0701),float3(.0089,.0058,.0037),"
                           "float3(.9039,0,.0216),float3(.9725,.5447,0)).g > .035",
            "arch16_lid": "sampleRoot(16,2,float3(2.6191,10.5796,165.6951),float3(.017,.0069,.0045),"
                          "float3(1,0,0),float3(.8492,.5467,0)).r == .017",
            "arch16_crease": "sampleRoot(16,3,float3(3.3691,10.7012,165.8201),float3(.0101,.0043,.0032),"
                             "float3(1,0,0),float3(.949,.5502,0)).g == .0043",
            "arch18": "sampleRoot(18,3,float3(-2.6,9.9495,147.3552),float3(.0276,.0092,.004),"
                      "float3(.9576,0,.0153),float3(.949,.5586,0)).g > .08",
            "arch18_right": "arch18(float3(.0783,.0246,.0143)).g > .10",
            "arch18_texture": "arch18(float3(.0783,.0246,.0143)).g > 1.5 * arch18(float3(.0783,.0246,.0143)*.25).g "
                              "&& arch18(float3(.0783,.0246,.0143)).r > 1.15*arch18(float3(.0783,.0246,.0143)).g",
            "arch18_end": "sampleRoot(18,3,float3(-3.75,9.5469,147.5),float3(.1273,.0505,.0257),"
                          "float3(.9587,0,.0039),float3(.9725,.5644,0)).g > .13",
            "arch20": "all(arch20(0)==arch20(1)) && arch20(2).r > .035 && arch20(3).g > .032 && arch20(3).a == 0",
            "arch20_lod2": "sampleRoot(20,3,float3(3.8494,12.9256,168.0165),float3(.0053,.0014,.0001),"
                           "float3(0,0,1),float3(.881,.5856,0)).g > .034",
            "arch20_lid": "sampleRoot(20,2,float3(4.3494,11.8075,166.8498),float3(.077,.0281,.0152),"
                          "float3(.3591,0,.818),float3(.8706,.5884,0)).r == .077",
            "temple20": "all(temple20(0)==temple20(1)) && temple20(2).r > .03 && temple20(3).g > .05",
            "wrap20": "sampleRoot(20,3,float3(-7.75,6.5848,168.375),float3(.0516,.0156,.0111),"
                      "float3(0,0,.2573),float3(.8044,.9188,0)).r == .0516",
            "arch23": "all(arch23(0)==arch23(2)) && arch23(1).r < .011 && arch23(3).g > .04 && arch23(3).a == 0",
            "arch23_lod2": "sampleRoot(23,3,float3(3.3834,9.0256,164.9131),float3(.0839,.0235,.0106),"
                           "float3(.1394,0,.8606),float3(.9333,.6055,0)).g > .07",
            "arch23_lid": "sampleRoot(23,1,float3(2.8834,8.7973,163.5381),float3(.1768,.0722,.0401),"
                          "float3(.9777,0,.0084),float3(.8745,.5526,0)).r == .1768",
            "temple23": "sampleRoot(23,3,float3(6.1875,5.1948,164.5625),float3(.0046,.0046,.0043),"
                        "float3(0,0,.9922),float3(.7243,.6486,0)).g > .04",
            "wrap23": "sampleRoot(23,3,float3(6.5,5.1077,164.9375),float3(.0054,.0076,.0213),"
                      "float3(0,0,.8761),float3(.7421,.6167,0)).b == .0213",
            "arch24": "all(arch24(1)==arch24(0)) && arch24(2).r > .035 && arch24(3).g > .035 && arch24(3).a == 0",
            "arch24_lod1": "sampleRoot(24,3,float3(-4.5,9.2096,169),float3(.0448,.0143,.0059),"
                           "float3(.6825,0,.2391),float3(.9804,.5948,0)).g > .05",
            "arch24_lid": "sampleRoot(24,3,float3(3,8.2977,167.55),float3(.0454,.0181,.0102),"
                          "float3(.0062,0,.9958),float3(.9307,.5511,0)).r == .0454",
            "temple24": "sampleRoot(24,3,float3(-8.92,1.5665,168.5),float3(.0108,.009,.0079),"
                        "float3(.0054,0,.9946),float3(.4171,.9781,0)).g > .062",
            "temple24_trim": "sampleRoot(24,3,float3(6.65,2.7172,168.5),float3(.025,.0184,.0152),"
                             "float3(.2044,0,.7956),float3(.4644,.9447,0)).g > .045",
            "arch9_lid": "sampleRoot(9,3,float3(-3.9,9.8236,168.625),float3(.028,.0102,.006),"
                         "float3(.085,0,.915),float3(.9569,.6161,0)).r == .028",
            "arch9_eye": "sampleRoot(9,3,float3(-4.325,10.27,170),float3(.0174,.0071,.0029),"
                         "float3(.15,.03,.82),float3(.96,.59,0)).r == .0174",
            "brim_edge": "brim(float3(6.4,6.2,150.4),0).a > .9 && brim(float3(6.4,6.2,150.4),1).a < .08",
            "under_brim": "brim(float3(-6.4,6.1,147.2),1).a > .9",
            "left17_black": "sampleRoot(17,1,float3(7.79124,4.72964,147.88165),float3(.03975,.03217,.02978),"
                            "float3(.0864,0,.82283),float3(.73538,.58039,0)).a > .99",
            "left17_chestnut": "sampleRoot(17,2,float3(7.77244,4.60874,147.89730),float3(.03190,.03077,.02760),"
                               "float3(.01708,0,.91359),float3(.72068,.61272,0)).a > .99",
            "left17_warm": "sampleRoot(17,2,float3(7.79124,4.72964,147.88165),float3(.24,.11,.07),"
                           "float3(.0864,0,.82283),float3(.73538,.58039,0)).a == 0",
            "left17_face": "sampleRoot(17,1,float3(7.79124,4.72964,147.88165),float3(.03975,.03217,.02978),"
                           "float3(.0864,0,.82283),float3(.73538,.58039,0),1).a == 0",
            "under_hat": "sampleRoot(17,2,float3(-3.9,9.05,153.9),float3(.014,.011,.009),"
                         "float3(0,0,1),float3(.37,.71,0)).a > .95",
            "peak22": "sampleRoot(22,2,float3(.00219,10.06104,169.56828),float3(.09108,.06769,.05194),"
                      "float3(.00525,0,.41228),float3(.99608,.70053,0)).a > .7",
            "fringe14": "fringe14(2,float3(.05614,12.12292,161.44998)).a > .95 && "
                        "fringe14(2,float3(.05614,12.12292,161.44998)).r > fringe14(1,float3(.05614,12.12292,161.44998)).r",
            "fringe14_grey": "fringe14(3,float3(.05614,12.12292,161.44998)).a == 0",
            "fringe14_skin": "fringe14(2,float3(1.08882,11.99829,161.87813)).a == 0 && "
                             "sampleRoot(14,1,float3(.05614,12.12292,161.44998),float3(.26459,.14419,.09628),"
                             "float3(0,0,.53928),float3(.62419,.87966,0)).a == 0",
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
            # Use the painted linear values of the weaver's apron and skirt. Check both the
            # work points and nearby cloth that should remain unaffected by each treatment.
            "folds": "rub(18,0,0,.105).g > 1.45 * rub(18,0,0,.028).g",
            "wraps": "rub(1,1,float3(10,6,62)).g > 1.34 * rub(1,0,float3(10,6,62)).g",
            "elbow_cap": "rub(5,3,float3(38,8,121)).r < 1.92 * rub(5,0,float3(38,8,121)).r",
            "sun_quilt": "rub(11,2,float3(12,14,82)).g > 1.28 * rub(11,0,float3(12,14,82)).g",
            "back_quilt": "all(rub(11,2,float3(12,-14,82)) == rub(11,0,float3(12,-14,82)))",
            "escort_hem": "rub(16,1,float3(13,2,40)).r > 1.25 * rub(16,0,float3(13,2,40)).r",
            "escort_knee": "all(rub(16,1,float3(11,12,68)) == rub(16,0,float3(11,12,68)))",
            "basket_hip": "rub(20,3,float3(-11,14,81)).g > 1.55 * rub(20,0,float3(-11,14,81)).g",
            "basket_tie": "all(rub(20,3,float3(12,20,81)) == rub(20,0,float3(12,20,81)))",
            "florist_hip": "rub(21,3,float3(10,19,82),.045,.045,float3(0,1,0)).g > "
                           "1.55 * rub(21,0,float3(10,19,82),.045,.045,float3(0,1,0)).g",
            "florist_tie": "all(rub(21,3,float3(-8,16,91)) == rub(21,0,float3(-8,16,91)))",
            "short_sleeves": "rub(21,3,float3(32,1,127)).g > 1.52 * rub(21,0,float3(32,1,127)).g",
            "silt": "rub(21,1,float3(11,8,31)).g > 1.46 * rub(21,0,float3(11,8,31)).g",
            "tunic_hem": "rub(23,1,float3(11,8,70)).g > 1.46 * rub(23,0,float3(11,8,70)).g",
            "long_hem": "rub(13,1,float3(10,18,21)).r > 1.19 * rub(13,0,float3(10,18,21)).r",
            "clean_apron": "all(rub(13,1,float3(10,18,59)) == rub(13,0,float3(10,18,59)))",
            "dust_border": "rub(9,1,float3(14,16,39)).r > 1.7 * rub(9,0,float3(14,16,39)).r",
            "clean_pleat": "all(rub(9,1,float3(11,13,73)) == rub(9,0,float3(11,13,73)))",
            "case_hip": "rub(9,3,float3(17,5,95)).r > 1.1 * rub(9,0,float3(17,5,95)).r",
            "case_subtle": "rub(9,3,float3(17,5,95)).r < 1.52 * rub(9,0,float3(17,5,95)).r",
            "free_hip": "all(rub(9,3,float3(-17,5,95)) == rub(9,0,float3(-17,5,95)))",
            "case_elbow": "rub(9,3,float3(47,0,143)).r < 1.52 * rub(9,0,float3(47,0,143)).r",
            "host_hip": "rub(13,3,float3(9,15,86)).g > 1.6 * rub(13,0,float3(9,15,86)).g",
            "host_sash": "all(rub(13,3,float3(10,16,112)) == rub(13,0,float3(10,16,112)))",
            "host_elbow": "rub(13,3,float3(-39,2,115)).g > 1.6 * rub(13,0,float3(-39,2,115)).g",
            "host_sun": "rub(13,2,float3(-26,1,125)).g > 1.39 * rub(13,0,float3(-26,1,125)).g",
            "dust": "rub(1,1,float3(11,13,60)).r > 1.35 * rub(1,0,float3(11,13,60)).r",
            "clean": "all(rub(1,1,float3(11,13,98)) == rub(1,0,float3(11,13,98)))",
            "sun": "rub(11,2,float3(21,5,143)).g > 1.40 * rub(11,0,float3(21,5,143)).g",
            "lap": "rub(2,2,float3(12,14,71)).g > 1.25 * rub(2,0,float3(12,14,71)).g",
            "shade": "all(rub(2,2,float3(12,-14,71)) == rub(2,0,float3(12,-14,71)))",
            "sleeve": "rub(5,3,float3(38,8,121)).r > 1.60 * rub(5,0,float3(38,8,121)).r",
            "centre": "all(rub(7,3,float3(0,-14,96)) == rub(7,0,float3(0,-14,96)))",
            "back": "rub(5,3,float3(14,0,97)).r == rub(5,0,float3(14,0,97)).r",
            "belt": "rub(7,3,float3(14,0,97)).r > rub(7,0,float3(14,0,97)).r",
            "plain": "all(panel(0,1,0)==0)",
            "trousers": "panel(1,1,float2(2.44491,-2.97676)).g==1",
            "split_skirt": "panel(15,2,float2(2.28284,-6.35249)).g==1",
            "wrist": "all(panel(15,2,float2(.392,-2.46004))==0)",
            "cuff": "panel(1,1,float2(-1.06192,0)).b==1",
            "sash9": "all(panel(9,2,float2(4.66247,-3.21861))==0)",
            "border9": "panel(9,5,float2(2.78574,-1.34992)).b==1",
            "pleat9": "panel(9,2,float2(6.52996,-5.88797)).g==1 && panel(9,2,float2(2.30538,-2.4622)).g==1",
            "oilcloth6": "all(panel(6,7,float2(-3.09644,0))==0)",
            "legs14": "panel(14,1,float2(2.44491,-2.97676)).r==1 && panel(14,1,float2(4.18064,-3.69544)).r==1",
            "apron14": "panel(14,1,float2(-4.81033,0)).g==1",
            "collar18": "all(panel(18,2,float2(.392,-2.46004))==0)",
            "other_rope": "all(panel(9,8,float2(5.80087,-4.37455))==0) && all(panel(0,8,float2(6.79497,-.31974))==0)",
            "leather": "all(panel(1,7,0)==0)",
            "prop": "all(panel(1,1,float2(.07,-.07))==0)",
            "reed": "all(panel(2,1,.23)==0)",
            "pilot_front": "panel(2,1,float2(4.10591,-4.14478)).r==1",
            "pilot_tie": "panel(2,1,float2(-.612,0)).b==1",
            "pilot_linen": "all(panel(2,2,0)==0)",
            "pilot_skin": "all(paint(2,float3(1,0,0),0,1,1,0,3,float3(40,7,133))==.1)",
            "straw": "all(fray(2,140)==0) && fray(2,43).r==1",
            "sling": "all(fray(8,89)==0) && fray(8,55).b==1",
            "cape": "fray(23,123).g==1 && fray(23,85).g==1 && all(fray(0,125)==0)",
            "quilt_join11": "corner(11,3,float2(.1,.9),float2(3.50478,-2.43196),float3(2,12,106)).r==1",
            "quilt_hem11": "corner(11,3,float2(.1,.9),float2(3.50478,-2.43196),float3(2,12,52)).g==1",
            "quilt_lap11": "abs(corner(11,3,float2(.1,.9),float2(3.50478,-2.43196),float3(2,12,79.5)).g-.5)<.001",
            "trouser11": "panel(11,1,float2(2.44491,-2.97676)).g==1",
            "vent11": "panel(11,2,float2(.392,-2.46004)).b==1",
            "waist11": "all(panel(11,2,float2(2.39795,-5.25724))==0)",
            "undercoat24": "panel(24,1,float2(5.80087,-3.40406)).g==1 && panel(24,1,float2(6.71454,-2.6434)).g==1",
            "coat24": "panel(24,1,float2(.48468,-4.90105)).r==1 && all(panel(24,11,float2(9.58731,-2.07788))==0)",
            "hem24": "fray(24,float3(-12,20,33)).g==1 && fray(24,float3(24,-12,28)).g==1",
            "mantle24": "fray(24,float3(23,11,125)).g==1 && fray(24,float3(6,17,129)).b==1",
        }
        # Model, slot, expected dye (0 keep, 1 main, 2 layer, 3 trim), two UE UV sets and bind cm.
        # Include scaled gear, nearby cloth, zero-offset cuffs and reduced apron folds.
        samples = (
            ("m18_shoulder_l", 18, 8, 1, 0, 1, 5.80087376, -3.3745451, 15.131659, -.803659, 112.33072),
            ("m18_shoulder_r", 18, 8, 1, 0, 1, 6.79497194, .68026114, -16.041553, .871887, 112.80782),
            ("m18_darn", 18, 8, 0, 0, 1, 5.3715744, -4.92460775, -1.303301, 16.354395, 54.15771),
            ("m18_thread", 18, 8, 0, .00380332, .3122468, .00646564, -.16918039, -76.90711, -.525386, 122.36903),
            ("m07_lod2_gear7_4345_2", 7, 4, 0, 0.0291074626, 0.824217081, 0.0416113585, 0.73281002, -63.7294159, -1.57609653, 114.923416),
            ("m12_lod2_gear12_566_1", 12, 2, 0, -0.835932016, 1.72507071, -1.42079878, 2.23653316, -14.3343191, 16.2528381, 94.7321625),
            ("m12_lod2_gear12_1227_2", 12, 2, 0, -1.00332689, 1.52383685, -1.70174336, 1.89080787, -16.9283485, 8.91472244, 106.794548),
            ("m15_lod2_gear15_676_0", 15, 2, 0, 6.08230591, 1.76832843, 10.3404112, 2.32111239, -9.88758755, 9.27403259, 105.057442),
            ("m15_lod2_gear15_1687_1", 15, 2, 0, 6.18195772, 1.5134306, 10.5174656, 1.88818038, -5.74937296, 12.7851381, 106.603119),
            ("m20_lod2_gear20_705_1", 20, 1, 0, 16.3658314, -423.42926, 27.8219166, -720.529663, 1.6059134, -7.00051403, 178.934998),
            ("m20_lod2_gear20_705_2", 20, 1, 0, 1.79685891, -403.735718, 3.05466056, -687.050842, 1.28826272, -6.99059534, 179.679382),
            ("m01_lod0_hem1", 1, 1, 3, 0, 1, 0, 1, 46.9526215, 3.63072872, 127.802155),
            ("m14_lod0_hem14", 14, 1, 3, 0, 1, 0, 1, 59.0073814, 5.51298237, 116.027237),
            ("m16_lod0_hem16", 16, 1, 3, 0, 1, 0, 1, 64.7057877, 2.05293369, 134.971436),
            ("m19_lod0_hem19", 19, 1, 3, 0, 1, 0, 1, 49.4165764, 7.77551699, 128.574295),
            ("m01_lod1_fold1", 1, 1, 3, 0.200056016, 0.893706441, 0.210421905, 0.867408216, 49.0279808, 3.44134283, 128.953308),
            ("m01_lod2_fold2", 1, 1, 3, 0.371140569, 0.926306069, 0.375215054, 0.982631087, 49.2102814, 2.70481324, 130.683945),
            ("m17_lod1_apron", 17, 1, 2, 4.0877924, -2.23333645, -0.112768188, -1.97036195, 19.8969536, 11.0817604, 71.0052567),
            ("m12_lod0_near12", 12, 6, 1, 7.36906815, -3.30999994, 12.5254049, -6.32047176, -1.33304596, -13.3358183, 67.8093948),
            ("m22_lod0_near22", 22, 2, 1, 7.37564993, -3.28000021, 12.5319862, -6.29047203, -1.88205981, -17.4404678, 67.4450531),
            ("m23_lod2_near23", 23, 1, 1, 0.557597578, -2.51594877, 0.949593902, -4.97598457, -5.2415576, -11.6367626, 69.6007462),
            ("m01_lod0_keep1", 1, 1, 0, 0, 1, 0, 1, -9.04861736, -17.2778511, 138.488998),
            ("m14_lod0_keep14", 14, 1, 0, 0, 1, 0, 1, 70.8773956, 10.7270632, 85.974411),
            ("m19_lod0_keep19", 19, 1, 0, 0, 1, 0, 1, 60.5130081, 16.5433922, 114.748123),
            ("m15_lod0_keep15", 15, 1, 0, 0, 1, 0, 1, -75.0705414, 1.81082487, 133.823975),
            ("m15_lod0_panel14", 15, 2, 2, 0, 1, 3.40478325, -2.33196282, -9.08498955, 0.435465425, 111.052895),
            ("m15_lod0_panel15", 15, 2, 2, 0, 1, 6.59561968, -3.34395838, 10.7842655, 2.57977486, 111.200485),
            ("m15_lod0_panel16", 15, 2, 2, 0, 1, 2.28284049, -5.35249233, -1.70543003, 12.4050474, 111.092468),
            ("m15_lod0_panel17", 15, 2, 2, 0, 1, 2.39794827, -4.25723743, -0.404230833, -4.40718794, 111.265602),
            ("m15_lod0_panel18", 15, 1, 3, 0, 1, -0.990954101, 1, 10.2155914, -0.150107622, 118.659531),
            ("m15_lod0_panel22", 15, 2, 0, 0, 1, 1.53849483, -4.800313, -10.3723259, 11.3442402, 60.0431862),
            ("m15_lod0_panel24", 15, 2, 1, 0, 1, 6.52996159, -4.88797379, 38.1576004, -2.45450211, 129.431778),
        )
        for key, model, slot, role, u, v, du, dv, x, y, z in samples:
            call = f"corner({model},{slot},float2({u},{v}),float2({du},{dv}),float3({x},{y},{z}))"
            probes[key] = f"dot({call},float3(1,2,3)) == {role}"
        # Compare the fitted game curve with the offline lamp check at
        # reference depth, including the two ends of its gain ramp.
        def vector(rgb):
            return "float3(" + ",".join(f"{v:.9f}" for v in rgb) + ")"

        # Bind cm on exposed pieces, representative linear grounds and sRGB thread.
        # Bound the change relative to the *same* unworn fold. These are shader
        # regressions only. The city readings still have to establish visibility.
        main, layer, trim = (1, 0, 0), (0, 1, 0), (0, 0, 1)
        def swatch(name, model, wear, pos, panel, dye, old, low=1., high=1.):
            args = f"{vector(pos)},{vector(old)},{vector(surface_palette.linear(dye))},{vector(panel)}"
            used, clean = (f"rub({model},{w},{args})" for w in (wear, 0))
            if low == high == 1.:
                probes[name] = f"all({used} == {clean})"
            else:
                gain = f"(luminance({used}) / luminance({clean}))"
                probes[name] = f"{low} < {gain} && {gain} < {high}"
            return used

        tunic = (.030, .037, .044)
        swatch("pilot_hip", 2, 3, (-10, 13, 82), main, "786e48", tunic, 1.55, 1.90)
        swatch("pilot_trail", 2, 3, (-13, 12, 76), main, "786e48", tunic, 1.45, 1.95)
        swatch("pilot_turn", 2, 3, (40, 7, 133), main, "786e48", (.045,) * 3, 1.63, 1.95)
        swatch("pilot_clear_tie", 2, 3, (12, 19, 86), trim, "352028", (.079, .035, .032))
        swatch("pilot_clear_back", 2, 3, (-10, -9, 82), main, "786e48", tunic)
        swatch("pilot_sun", 2, 2, (-10, 13, 71), main, "254b30", tunic, 1.70, 2.20)
        swatch("pilot_taper", 2, 2, (-10, 13, 86), main, "254b30", tunic, 1.10, 1.45)
        swatch("pilot_lap_tie", 2, 2, (12, 19, 80), trim, "45564b", (.079, .035, .032))
        mantle = (.043, .048, .043)
        swatch("runner_sun", 4, 2, (33, 1, 128), layer, "6b6d76", mantle, 1.48, 1.85)
        swatch("runner_shade", 4, 2, (3, 7, 133), layer, "6b6d76", (.036, .038, .039), 1.10, 1.35)
        swatch("runner_knife", 4, 3, (11, 12, 85), main, "235f63", (.056, .060, .062), 1.60, 1.95)
        swatch("runner_cord", 4, 3, (-1, 16, 85), trim, "352028", (.041,) * 3)
        swatch("runner_arm", 4, 3, (-35, -2, 135), main, "235f63", (.057, .060, .064), 1.43, 1.85)
        brocade = (.049, .019, .029)
        for thread in ("505a34", "6a4a31", "3e5579"):
            swatch("factor_bend_" + thread, 5, 3, (-38, -2, 110), main, thread, brocade, 1.43, 1.65)
            swatch("factor_rear_" + thread, 5, 3, (43, -1, 116), main, thread, brocade, 1.10, 1.32)
        swatch("factor_hem", 5, 3, (46, 7, 118), trim, "352028", (.019, .037, .034))
        swatch("factor_silt", 5, 1, (15, 19, 32), layer, "617559", (.017, .039, .036), 1.12, 1.50)
        swatch("factor_skirt", 5, 1, (15, 19, 60), layer, "617559", (.017, .039, .036))
        swatch("case_panel", 9, 3, (16, 10, 94), layer, "44787b", (.045, .047, .053), 1.26, 1.46)
        elbow = swatch("case_arm", 9, 3, (47, -5, 148), main, "173d5e", (.040,) * 3, 1.32, 1.60)
        probes["case_blue"] = f"{elbow}.r > .026 && {elbow}.b > 2 * {elbow}.r"
        swatch("scribe_vest", 10, 3, (11, 12, 92), main, "53748b", (.021, .029, .042), 1.65, 1.90)
        swatch("scribe_brush", 10, 3, (-11, 12, 92), main, "53748b", (.022, .029, .042))
        swatch("scribe_sleeve", 10, 3, (-37, -3, 133), layer, "808b90", (.119, .101, .064), 1.35, 1.70)
        swatch("scribe_band", 10, 3, (-46, 1, 132), trim, "20273c", (.021, .028, .042))
        quilt = (.046, .035, .049)
        warrant = swatch("warrant", 11, 3, (-11, 15, 90), layer, "235f63", quilt, 1.25, 1.51)
        probes["warrant_teal"] = f"{warrant}.b > {warrant}.g && {warrant}.g > 2 * {warrant}.r"
        swatch("warrant_clear", 11, 3, (11, 15, 90), layer, "235f63", quilt)
        swatch("quilt_dust", 11, 1, (12, 17, 44), layer, "505a34", quilt, 1.24, 1.48)
        swatch("quilt_clean", 11, 1, (12, 17, 73), layer, "505a34", quilt)
        damask = (.033, .020, .028)
        for thread in ("53748b", "04463a", "345e46"):
            swatch("broker_left_" + thread, 12, 3, (45, 3, 119), main, thread, damask, 1.20, 1.45)
            swatch("broker_right_" + thread, 12, 3, (-52, 8, 117), main, thread, damask, 1.20, 1.43)
        swatch("broker_edge", 12, 3, (49, 4, 119), trim, "352028", (.022, .017, .019))
        swatch("broker_hip", 12, 3, (12, 13, 93), main, "53748b", damask, 1.45, 1.65)
        swatch("madder_hem", 12, 1, (7, 19, 30), main, "794847", (.032, .020, .026), 1.35, 1.65)
        swatch("madder_high", 12, 1, (7, 19, 63), main, "794847", (.032, .020, .026))
        pleat = (.021, .022, .018)
        swatch("celadon_dust", 13, 1, (10, 18, 21), layer, "758c7a", pleat, .60, .78)
        swatch("petrol_dust", 13, 1, (10, 18, 21), layer, "104148", pleat, 1.33, 1.53)
        swatch("russet_apron", 13, 3, (9, 15, 86), layer, "794847", (.031, .026, .023), 1.36, 1.66)
        swatch("indigo_apron", 13, 3, (9, 15, 86), layer, "20273c", (.031, .026, .023), 2.92, 3.24)
        for thread in ("808b90", "39221a", "947751", "415660"):
            swatch("maker_fold_" + thread, 14, 3, (-7, 18, 81), layer, thread, (.043, .034, .026), 1.40, 2.30)
        swatch("maker_arm", 14, 3, (-27, -3, 132), main, "235f63", (.044, .031, .023), 1.50, 1.95)
        swatch("maker_sash", 14, 3, (-7, 18, 99), trim, "59282a", (.045,) * 3)
        swatch("maker_shin", 14, 1, (13, 6, 31), main, "657655", (.052, .045, .036), 1.15, 1.40)
        for coat, panel in (("104148", "3e5579"), ("794847", "36385b")):
            swatch("instructor_fold_" + panel, 15, 3, (-10, 10, 85), layer, panel, (.214, .184, .117), 1.53, 1.90)
            swatch("instructor_arm_" + coat, 15, 3, (41, 1, 135), main, coat, (.249, .215, .138), 1.45, 1.95)
            swatch("instructor_inside_" + coat, 15, 3, (-35, 0, 134), main, coat, (.183, .161, .105), 1.35, 2.05)
        swatch("instructor_tie", 15, 3, (8, 14, 86), trim, "53748b", (.128, .025, .034))
        swatch("instructor_wrap", 15, 3, (-50, 0, 135), main, "104148", (.045,) * 3)
        for thread in ("1c4234", "527a70", "2f634f"):
            swatch("sword_" + thread, 16, 3, (18, 10, 90), main, thread, (.034, .047, .052), 1.30, 1.65)
        swatch("escort_free_hip", 16, 3, (-18, 10, 90), main, "1c4234", (.034, .046, .047))
        swatch("escort_elbow", 16, 3, (-39, 1, 134), main, "1c4234", (.035, .050, .062), 1.30, 1.60)
        swatch("escort_mantle", 16, 3, (39, 1, 134), layer, "44787b", (.045,) * 3)
        field = (.041, .045, .026)
        for thread in ("776e69", "59282a", "352028", "8f634b"):
            swatch("field_fold_" + thread, 17, 3, (-8, 14, 84), layer, thread, (.049, .041, .024), 1.51, 1.96)
        swatch("field_sleeve", 17, 3, (-34, 5, 120), main, "6a4a31", field, 1.53, 1.90)
        swatch("field_tie", 17, 3, (12, 16, 90), trim, "59282a", field)
        swatch("field_sun", 17, 2, (27, 2, 125), main, "8e6851", field, 1.33, 1.60)
        swatch("field_shade", 17, 2, (5, 13, 85), layer, "39221a", field)
        apron = (.052, .052, .030)
        swatch("basket_fold", 21, 3, (8, 18, 85), layer, "8e6851", apron, 1.31, 1.55)
        swatch("basket_ridge", 21, 3, (10, 19, 82), layer, "8e6851", (.146, .146, .098), 1.13, 1.33)
        swatch("basket_dark", 21, 3, (8, 18, 85), layer, "104148", apron, 1.67, 2.10)
        swatch("basket_linen", 21, 3, (-31, 3, 132), main, "605743", (.148, .060, .055), 1.59, 1.90)
        swatch("basket_sash", 21, 3, (-8, 16, 91), trim, "352028", apron)
        robe = (.116, .097, .060)
        wine = swatch("robe_edge", 22, 1, (11, 21, 26), main, "5a2e38", robe, 1.10, 1.28)
        probes["wine_ground"] = f"{wine}.r > 2 * {wine}.g"
        swatch("robe_clear", 22, 1, (11, 21, 50), main, "5a2e38", robe)
        swatch("robe_under", 22, 1, (11, 21, 18), layer, "92856c", (.045, .028, .019))
        smock = (.022, .039, .037)
        teal = swatch("horn_teal", 23, 3, (15, 11, 90), main, "235f63", smock, 1.38, 1.66)
        probes["horn_colour"] = f"{teal}.b > 2 * {teal}.r && {teal}.g > 2 * {teal}.r"
        swatch("horn_wine", 23, 3, (15, 11, 90), main, "5a2e38", smock, 1.38, 1.66)
        swatch("horn_free", 23, 3, (-14, 11, 90), main, "235f63", smock)
        swatch("horn_arm", 23, 3, (-33, 5, 126), main, "235f63", (.021, .038, .042), 1.33, 1.65)
        clay = (.039, .029, .038)
        swatch("tasset", 24, 3, (17, 20, 62), main, "8e6851", clay, 1.50, 1.90)
        swatch("tasset_clear", 24, 3, (15, 18, 50), main, "8e6851", clay)
        swatch("watch_arm", 24, 3, (-41, 1, 129), main, "8e6851", (.042, .050, .069), 1.60, 1.90)
        swatch("watch_mantle", 24, 3, (35, 4, 135), layer, "182a22", (.067, .074, .073))

        # Staged Face and Body triangles, bind cm and linear D, MSK.rb and ORM.rg.
        # Both sides of the ridge, plus the nearest dark crease or lid.
        # Zero floor means the entire colour and scalp coverage must stay put.
        brows = (
            # Model, LOD, position, colour, mask, surface, minimum G in greying mode
            (1, 0, (-2.025,14.69782,167.0101), (.01658,.00470,.00258), (.26774,.71903), (.95809,.60331), .045),
            (1, 1, (5.1,13.6717,167.1851), (.02453,.01054,.00528), (.47178,.47003), (.98039,.63548), .055),
            (1, 2, (3.45,14.6004,166.9601), (.03303,.01192,.00583), (.57048,.36188), (.94131,.60379), .055),
            (1, 1, (-1.675,14.108,166.3101), (.09842,.02996,.01251), (.68485,.24456), (.85098,.58562), 0),
            (4, 0, (-2.825,10.53005,153.4314), (.02767,.00973,.00591), (.96863,.07451), (.83914,.54941), .032),
            (4, 1, (2.5,10.80559,153.3814), (.02348,.00949,.00681), (.12506,.87494), (.92922,.62806), .04),
            (4, 2, (-2.45,10.64286,153.3064), (.01382,.00575,.00414), (.94560,.06638), (.85689,.53361), .03),
            (4, 0, (-2.525,10.04602,152.9564), (.07946,.03315,.02029), (.90493,.07075), (.82122,.54902), 0),
            (11, 0, (-5,11.87127,168.4496), (.00489,.00157,.00075), (.88745,.06547), (.97255,.53584), .035),
            (11, 1, (1.825,13.18572,167.4496), (.01212,.00323,.00050), (.08173,.91827), (.85758,.60807), .04),
            (11, 2, (4.45,12.2647,168.3996), (.01229,.00609,.00492), (.01135,.98865), (.98824,.63767), .035),
            (11, 0, (2.95,12.18723,167.0996), (.07476,.03334,.01956), (.96434,.03249), (.85566,.59532), 0),
            (21, 0, (-5.35,8.85775,156.8952), (.08055,.02222,.00955), (.45425,.48703), (.77914,.64279), .06),
            (21, 1, (2.6,10.54833,156.7952), (.06455,.02069,.00991), (.37368,.43417), (.98039,.68636), .055),
            (21, 2, (-3.95,10.09448,156.9202), (.06748,.01804,.00827), (.32018,.63943), (.97647,.67241), .055),
            (21, 0, (4.025,9.57005,155.0452), (.06905,.02742,.01891), (.02797,1), (.96583,.60904), 0),
        )
        for model, lod, pos, colour, (red, blue), (ao, rough), floor in brows:
            args = f"{vector(pos)},{vector(colour)},float3({red},0,{blue}),float3({ao},{rough},0)"
            original = f"float4({vector(colour)},0)"
            grey = f"sampleRoot({model},3,{args})"
            chestnut = f"sampleRoot({model},2,{args})"
            if floor:
                check = f"{grey}.g > {floor} && {grey}.a == 0 && all(sampleRoot({model},1,{args})=={original})"
                check += f" && {chestnut}.r > .04" if model == 11 else f" && all({chestnut}=={original})"
            else:
                check = f"all({grey}=={original}) && all({chestnut}=={original})"
            probes[f"ridge{model}_lod{lod}_{'paint' if floor else 'lid'}"] = check

        ground = tuple(surface_palette.lab([.045] * 3))
        for dye in ("182a22", "794847", "ad9e8b"):
            colour = vector(surface_palette.linear(dye))
            expected = vector(surface_palette.from_lab(np.array(looks.lamp_panel(ground, dye))))
            lit = f"rub(1,0,0,.045,{colour}) * float3(1,.45,.125)"
            probes[f"lamp_{dye}"] = f"all(abs({lit} - {expected}) < .00001)"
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
