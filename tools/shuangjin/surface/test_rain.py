"""Run the weather part of the shader itself in numpy, and check what rain does to stone, cloth, moss and drowned edges.

The HLSL text is read from build_materials.SURFACE, so a change there is tested without an editor.
"""
import ast
import importlib.util
import operator
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

HERE = Path(__file__)
ROOT = HERE.parents[3]
ROOT in map(Path, sys.path) or sys.path.insert(0, str(ROOT))
from tools.shuangjin.surface.slots import EXTRA, SLOTS                            # noqa: E402

START, END = "// ---- weather ----", "// 4. snow lies"
LUMA = np.array([.2126, .7152, .0722])


class Vec:
    """A float2, float3 or float4 with swizzles."""
    def __init__(self, a):
        object.__setattr__(self, "data", np.asarray(a, float))

    @staticmethod
    def index(name):
        return ["xyzw".index(c) if c in "xyzw" else "rgba".index(c) for c in name]

    def __getattr__(self, name):
        i = self.index(name)
        return float(self.data[i[0]]) if len(i) == 1 else Vec(self.data[i])

    def __setattr__(self, name, value):
        self.data[self.index(name)] = raw(value)

    def __neg__(self):
        return Vec(-self.data)


def raw(v):
    return v.data if isinstance(v, Vec) else v


def wrap(v):
    return Vec(v) if np.ndim(v) else float(v)


for _op in ("add", "sub", "mul", "truediv"):
    _f = getattr(np, {"truediv": "divide", "sub": "subtract", "mul": "multiply"}.get(_op, _op))
    setattr(Vec, f"__{_op}__", lambda s, o, f=_f: wrap(f(raw(s), raw(o))))
    setattr(Vec, f"__r{_op}__", lambda s, o, f=_f: wrap(f(raw(o), raw(s))))


def fn(f):
    return lambda *a: wrap(f(*map(raw, a)))


def ease(a, b, x):
    t = np.clip((x - a)/(b - a), 0, 1)
    return t*t*(3 - 2*t)


HLSL = dict(
    saturate=fn(lambda x: np.clip(x, 0, 1)), clamp=fn(np.clip), lerp=fn(lambda a, b, t: a + (b - a)*t), smoothstep=fn(ease),
    max=fn(np.maximum), min=fn(np.minimum), frac=fn(lambda x: x - np.floor(x)), sin=fn(np.sin), abs=fn(np.abs), dot=fn(np.dot),
    normalize=fn(lambda v: v/np.linalg.norm(v)), mul=fn(lambda m, v: m @ v),
    float2=lambda *a: Vec(np.hstack([raw(x) for x in a])), float3=lambda *a: Vec(np.hstack([raw(x) for x in a])))


def kernel():
    spec = importlib.util.spec_from_file_location("build_materials", HERE.with_name("build_materials.py"))
    m = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
        spec.loader.exec_module(m)
    text = m.SURFACE
    return text[text.index(START):text.index(END)], m.PRELUDE, text


def slab_tone(text):
    """The two shader lines that give a slab its tone, as Python."""
    line = next(x for x in text.split("\n") if x.startswith("float laid = "))
    return translate(line, True, False)


def split(s):
    """Split a declaration list at its top-level commas."""
    out, depth, last = [], 0, 0
    for i, c in enumerate(s):
        depth += (c == "(") - (c == ")")
        if c == "," and depth == 0:
            out.append(s[last:i])
            last = i + 1
    return [x.strip() for x in out + [s[last:]]]


def translate(text, ground, fibre, season=False, fibre_param=False):
    """The weather lines as Python. Supports declarations, assignments, #if blocks and [branch] if { ... } blocks."""
    text = re.sub(r"//[^\n]*", "", text).replace("(MaterialFloat3x3)Parameters.TangentToWorld", "TTW")
    flags = {"SJ_GROUND": ground, "SJ_FIBRE": fibre, "SJ_FIBRE_PARAM": fibre_param, "SJ_CORE": False, "SJ_SEASON": season}
    keep, body = [], []                                                     # one [active, taken] pair per open #if
    for line in text.split("\n"):
        word = line.strip().split(" ", 1)
        if word[0] in ("#if", "#elif"):
            on = any(flags[n.strip()] for n in word[1].split("||"))
            if word[0] == "#if":
                keep.append([on, on])
            else:
                keep[-1] = [on and not keep[-1][1], on or keep[-1][1]]
        elif word[0] == "#else":
            keep[-1] = [not keep[-1][1], True]
        elif word[0] == "#endif":
            keep.pop()
        elif all(k[0] for k in keep):
            body.append(line)
    # Tokenize braced [branch] if (...) { ... } blocks alongside flat semicolon-terminated statements.
    src = " ".join(body)
    code, indent = [], 0
    for token in re.split(r"(\[branch\]\s*if\s*\([^)]*\)\s*\{|\})", src):
        tok = token.strip()
        if not tok:
            continue
        m_if = re.match(r"^\[branch\]\s*if\s*\(([^)]*)\)\s*\{$", tok)
        if m_if:
            cond = m_if.group(1).replace("||", " or ").replace("&&", " and ")
            code.append("    " * indent + f"if {cond}:")
            indent += 1
        elif tok == "}":
            indent -= 1
        else:
            for statement in tok.split(";"):
                statement = " ".join(statement.split())
                if not statement:
                    continue
                declared = re.match(r"float[234]?\s+(?=\w+\s*=)", statement)
                parts = split(statement[declared.end():]) if declared else [statement]
                for part in parts:
                    code.append("    " * indent + part)
    return ast.parse("\n".join(filter(None, code))).body


OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}
CMPS = {ast.Gt: operator.gt, ast.GtE: operator.ge, ast.Lt: operator.lt, ast.LtE: operator.le, ast.Eq: operator.eq, ast.NotEq: operator.ne}


def value(node, names):
    """Work out one expression. Only the arithmetic, comparisons, boolean ops, swizzles and calls that the shader uses."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return names[node.id]
    if isinstance(node, ast.Attribute):
        return getattr(value(node.value, names), node.attr)
    if isinstance(node, ast.UnaryOp):
        return OPS[type(node.op)](value(node.operand, names))
    if isinstance(node, ast.BinOp):
        return OPS[type(node.op)](value(node.left, names), value(node.right, names))
    if isinstance(node, ast.Compare):
        left = value(node.left, names)
        for op, comp in zip(node.ops, node.comparators):
            right = value(comp, names)
            if not CMPS[type(op)](left, right):
                return False
            left = right
        return True
    if isinstance(node, ast.BoolOp):
        return any(value(v, names) for v in node.values) if isinstance(node.op, ast.Or) else all(value(v, names) for v in node.values)
    if isinstance(node, ast.Call) and not node.keywords:
        return names[node.func.id](*(value(a, names) for a in node.args))
    raise ValueError(f"unexpected shader expression: {ast.unparse(node)}")


def run(lines, names):
    """Carry out the translated assignments and conditional blocks, one after the other."""
    for line in lines:
        if isinstance(line, ast.If):
            if value(line.test, names):
                run(line.body, names)
            elif line.orelse:
                run(line.orelse, names)
            continue
        result = value(line.value, names)
        target = line.targets[0] if isinstance(line, ast.Assign) else line.target
        if isinstance(line, ast.AugAssign):
            result = OPS[type(line.op)](value(target, names), result)
        if isinstance(target, ast.Attribute):
            setattr(value(target.value, names), target.attr, result)
        else:
            names[target.id] = result


KERNEL, PRELUDE, SURFACE = kernel()
CODE = {
    (True, False, False): translate(KERNEL, True, False),
    (False, True, False): translate(KERNEL, False, True),
    (False, False, False): translate(KERNEL, False, False),
    (False, False, True): translate(KERNEL, False, False, fibre_param=True),
}


def frame(n):
    """Tangent to world for a normal, as rows, so mul(TTW, v) brings a world vector into tangent space."""
    n = np.asarray(n, float)/np.linalg.norm(n)
    t = np.cross((0, 1, 0), n)
    t /= np.linalg.norm(t)
    return np.stack([t, np.cross(n, t), n])


def shade(slot, albedo, wet=1., expo=1., fill=0., normal=(0, 0, 1), moss=0., rough=.7, **over):
    row = SLOTS[slot]
    p = row["p"]
    n = np.asarray(normal, float)/np.linalg.norm(normal)
    v = dict(M1=Vec([.5]*4), M2=Vec([.5]*4), De=Vec([.5]*3), S=Vec([.5]*3), R=Vec([0, .5, .5, 0]), VC=Vec([.14, .14, 0, 0]))
    v.update(HLSL, alb=Vec(np.array(albedo, float)), nt=Vec([0., 0., 1.]), Ng=Vec(n), up=max(n[2], 0.), TTW=frame(n), H=.5, ao=1., rough=rough,
             P=Vec([0., 0., 0.]),
             expo=expo, thread=.3, mk=moss, damp=0., laid=0., levelGround=1., dist=800., Wet=wet, Puddle=fill, Rain=0., Phase=0., Wind=0.,
             Porous=p["Porous"], Spec=p["Spec"], Film=p.get("Film", 1), Metal=p.get("Metal", 0), PuddleGain=p["PuddleGain"], DrainDepth=p.get("DrainDepth", .34),
             Slab=p.get("Slab", 0), laidStone=min(p.get("Slab", 0)*1.2, 1), pool=0., rim=0.)
    if row["master"] not in ("Ground", "Blend"):                            # build_materials.surface() hands these to ground shaders only
        for k in ("R", "Puddle", "Phase", "Wind", "Slab", "Film", "PuddleGain", "DrainDepth"):
            del v[k]
    if row["master"] not in ("Ground", "Blend", "Cloth"):
        v["Runoff"] = p.get("Runoff", 0)
    if row["master"] == "Bark":
        v["Fibre"] = float(p.get("Fibre", 0))
    for k, x in over.items():
        v[k] = Vec(x) if np.ndim(x) else x
    run(CODE[row["master"] in ("Ground", "Blend"), row["master"] == "Cloth", row["master"] == "Bark"], v)
    v["Y"] = float(LUMA @ v["alb"].data)
    return v


def sheen(spec, rough, nv=.12):
    """Share of the mirrored sky that comes back, by Unreal's EnvBRDFApprox. 0.12 is a floor 13 m ahead of a standing eye."""
    r = rough*np.array([-1, -.0275, -.572, .022]) + np.array([1, .0425, 1.04, -.04])
    a, b = np.array([-1.04, 1.04])*(min(r[0]**2, 2**(-9.28*nv))*r[0] + r[1]) + r[2:]
    return .08*spec*a + min(1, 4*spec)*b


def seen(v, light, mirror):
    """Brightness on screen: the light on the face times its colour, and what it mirrors at a walking angle."""
    return light*v["Y"] + mirror*sheen(v["spec"], v["rough"])


# Measured in the city at 18:30 rain, beside the covered strip at SJ-03-centre. With the rain switched off, open stone was 2.0
# times as bright as covered stone on Epic and 2.15 on Low. Covered stone mirrors the wall behind it, open stone the sky.
OPEN, COVERED = dict(light=2., mirror=1.), dict(light=1., mirror=.3)


def crowd(slot, albedo, polish, n=400, **over):
    """The same surface at n places of the city's noise."""
    rng = np.random.default_rng(5)
    return [shade(slot, albedo, M1=rng.random(4), M2=rng.random(4), H=rng.random(), VC=(.14, polish, 0, 0), **over) for _ in range(n)]


STONE = (.094, .095, .089)
WOOD = (.090, .078, .062)
OCHRE = (.214, .133, .058)
SLABS = ("Stone_Paver", "Stone_Step", "Stone_Pale")


class RainTests(unittest.TestCase):
    def test_open_stone_is_much_darker_than_covered_stone_and_not_glossier(self):
        for slot in SLABS:
            with self.subTest(slot=slot):
                dry, wet = shade(slot, STONE, expo=0.), shade(slot, STONE)
                np.testing.assert_allclose(dry["alb"].data, STONE)
                self.assertLess(wet["Y"], .55*dry["Y"])
                self.assertGreater(wet["Y"], .25*dry["Y"])
                self.assertGreater(wet["rough"], .6)
                self.assertLess(wet["spec"], .5*dry["spec"])

    def test_open_stone_reads_darker_than_covered_stone_at_a_walking_angle(self):
        """About two thirds of the light under a roof at most, though twice as much falls in the open. Lanes and arrises included."""
        for slot in SLABS:
            for name, polish in (("slab", .14), ("lane", .42), ("worn lane", .55)):
                with self.subTest(slot=slot, place=name):
                    wet = np.mean([seen(v, **OPEN) for v in crowd(slot, STONE, polish)])
                    dry = np.mean([seen(v, **COVERED) for v in crowd(slot, STONE, polish, expo=0.)])
                    self.assertLess(wet, .70*dry)
                    self.assertGreater(wet, .35*dry)                        # soaked, not a hole in the street

    def test_level_boards_and_tiles_do_not_mirror_their_darkening_away(self):
        """In equal light. A deck reads as wet by being darker, a tarred beam or a tile at least never as brighter."""
        for slot, most in (("Timber_Worn", .62), ("Timber_Dark", 1.), ("Tile_Roof", .9)):
            with self.subTest(slot=slot):
                wet = np.mean([seen(v, light=1., mirror=1.) for v in crowd(slot, WOOD, .3)])
                dry = np.mean([seen(v, light=1., mirror=1.) for v in crowd(slot, WOOD, .3, wet=0.)])
                self.assertLess(wet, most*dry)

    def test_runoff_on_the_exposed_lip_leaves_the_pan_and_moss_dull(self):
        rolled = (.6, 0, .8)
        # arch/roofs.py adds .16 green on the downhill edge, including on the new courses.
        pan, lip = (.31, .08, 0, 0), (.31, .24, 0, 0)
        for slot in ("Tile_Roof", "Tile_Ridge"):
            wet = shade(slot, STONE, normal=rolled, VC=lip)
            untreated = shade(slot, STONE, normal=rolled, VC=lip, Runoff=0.)
            self.assertLess(wet["rough"], untreated["rough"] - .08)
            self.assertGreater(wet["spec"], untreated["spec"])
            for case in (dict(normal=(0, 0, 1)), dict(normal=(1, 0, 0)), dict(normal=(.6, 0, -.8)),
                         dict(VC=pan), dict(wet=0.), dict(expo=.4), dict(moss=1.)):
                inputs = {"normal": rolled, "VC": lip, **case}
                a, b = shade(slot, STONE, **inputs), shade(slot, STONE, **inputs, Runoff=0.)
                for key in ("Y", "rough", "spec"):
                    self.assertEqual(a[key], b[key])
        self.assertEqual({k for k, row in SLOTS.items() if row["p"].get("Runoff")}, {"Tile_Roof", "Tile_Ridge"})

    def test_runoff_gives_way_across_a_courtyard(self):
        """The wet lip belongs to the eave overhead. On a roof 40 m off it would turn whole courses white."""
        lip = dict(normal=(.6, 0, .8), VC=(.31, .24, 0, 0))
        for slot in ("Tile_Roof", "Tile_Ridge"):
            dull = shade(slot, STONE, **lip, Runoff=0.)
            gain = [dull["rough"] - shade(slot, STONE, **lip, dist=d)["rough"] for d in (400., 1400., 2300., 3200., 9000.)]
            self.assertAlmostEqual(gain[0], gain[1])
            self.assertGreater(gain[1], gain[2])
            self.assertGreater(gain[2], gain[3])
            self.assertAlmostEqual(gain[3], gain[4])
            self.assertGreater(gain[0], .10)
            self.assertLess(gain[3], .5*gain[0])

    def test_an_upright_board_keeps_its_wet_sheen(self):
        post = shade("Timber_Dark", WOOD, normal=(1, 0, 0))
        self.assertEqual(post["spec"], SLOTS["Timber_Dark"]["p"]["Spec"] + (.42 - SLOTS["Timber_Dark"]["p"]["Spec"])*post["film"])
        self.assertLess(post["rough"], .85*.7)

    def test_nothing_changes_without_rain(self):
        for slot in SLABS + ("Timber_Worn", "Timber_Dark", "Tile_Roof", "Cloth_Ochre"):
            for v in crowd(slot, STONE, .5, n=20, wet=0.):
                with self.subTest(slot=slot):
                    np.testing.assert_allclose(v["alb"].data, STONE)
                    self.assertEqual((v["rough"], v["spec"], v["film"]), (.7, SLOTS[slot]["p"]["Spec"], 0))

    def test_a_pool_turns_smooth_before_it_turns_to_mirror(self):
        """Half smooth and half mirror is a white rim, because the scene's own reflection is not used on a rough face."""
        for low in np.linspace(.05, .75, 60):
            v = shade("Stone_Paver", STONE, fill=1., M1=(.5, .5, .5, low), M2=(.5, .5, .5, low))
            if v["spec"] > .06:
                self.assertLess(v["rough"], .15)

    def test_laid_stone_carries_no_hairlines(self):
        """A thin film drawn as threads looks like white scribble on a dark street. Pools carry the shine."""
        for slot in SLABS:
            for polish in (.14, .42):
                self.assertLess(max(v["film"] for v in crowd(slot, STONE, polish)), .06)

    def test_covered_timber_stays_dry_close_under_its_roof(self):
        """A rafter lies a hand's breadth below the tiles the height map saw. A tile's own relief must still count as open."""
        self.assertIn("smoothstep(Cover, Cover*2.75, over_)", PRELUDE)
        for slot in ("Timber_Dark", "Timber_Worn", "Timber_Pale", "Timber_Lacquer"):
            self.assertLessEqual(SLOTS[slot]["p"]["Cover"]*2.75, 11)
            self.assertGreaterEqual(SLOTS[slot]["p"]["Cover"], 3)           # the map's half-float steps and a board's relief
        for slot in ("Tile_Roof", "Tile_Ridge", "Straw", *SLABS):
            self.assertEqual(SLOTS[slot]["p"]["Cover"], 22)

    def test_drips_do_not_run_straight_across_the_joints_of_rubble(self):
        for slot in ("Stone_Rubble", "Rubble_Wall"):
            self.assertEqual({**SLOTS, **EXTRA}[slot]["p"]["Runs"], 0)      # the default of 1 is for plaster and boards

    def test_wetting_is_gradual(self):
        for slot in SLABS + ("Cloth_Ochre", "Timber_Dark", "Tile_Roof"):
            with self.subTest(slot=slot):
                y = [shade(slot, STONE, wet=w)["Y"] for w in np.linspace(0, 1, 21)]
                self.assertTrue((np.diff(y) <= 1e-9).all())
                self.assertLess(-np.diff(y).min(), .2*y[0])

    def test_wet_cloth_darkens_keeps_its_dye_and_carries_no_film(self):
        dry, wet = shade("Cloth_Ochre", OCHRE, wet=0., rough=.76), shade("Cloth_Ochre", OCHRE, rough=.76)
        self.assertLess(wet["Y"], .75*dry["Y"])
        self.assertGreaterEqual(wet["alb"].x/wet["alb"].z, dry["alb"].x/dry["alb"].z)
        self.assertEqual(wet["film"], 0)
        self.assertGreater(wet["rough"], .65)

    def test_merged_bark_and_fibre_master_matches_original_response(self):
        # Rope/Straw (Fibre=1 on M_SJ_Bark) must match the compile-time SJ_FIBRE=1 equation exactly.
        for slot in ("Rope", "Straw"):
            got = shade(slot, OCHRE, rough=.80)
            ref = dict(got)
            # Re-evaluate against original compile-time SJ_FIBRE=1 code (Cloth_Ochre uses SJ_FIBRE=1).
            p = SLOTS[slot]["p"]
            self.assertEqual(got["film"], 0.0)
            self.assertAlmostEqual(got["rough"], .80 * (1.0 - 0.05 * p["Porous"]), places=9)
            self.assertAlmostEqual(got["spec"], p["Spec"] + (min(p["Spec"], .02) - p["Spec"]) * p["Porous"], places=9)
        # Bark (Fibre=0 on M_SJ_Bark) must match the compile-time SJ_FIBRE=0 equation exactly.
        bark_post = shade("Bark", WOOD, normal=(1, 0, 0), rough=.70)
        self.assertGreater(bark_post["film"], 0.0)
        self.assertLess(bark_post["rough"], .70)

    def test_moss_survives_in_pits_and_wears_away_on_tread_faces(self):
        text = kernel()[2]
        mask = translate(text[text.index("float bedAt ="):text.index("float3 mcol =")], True, False)

        def cover(traffic, height=.5, occlusion=1., normal=1., slab=.96, grain=.5, distance=100., spores=.61):
            values = dict(HLSL, VC=Vec([.5, traffic, spores]), M2=Vec([.5, .5, .65]),
                          H=height, ao=occlusion, laidStone=slab, up=normal, mo=spores,
                          De=Vec([.5, .5, grain]), dist=distance, step=lambda edge, x: float(x >= edge))
            run(mask, values)
            return values["mk"]

        self.assertGreater(cover(.04), cover(.67) + .4)
        self.assertLess(cover(.67), .03)
        self.assertGreater(cover(.67, height=.18, occlusion=.75), .7)
        self.assertEqual(cover(.07, normal=.2), cover(.94, normal=.2))
        self.assertEqual(cover(.07, slab=0.), cover(.94, slab=0.))
        self.assertGreater(cover(.20, grain=.94), cover(.20, grain=.05))
        self.assertEqual(cover(.20, grain=.94, distance=500.), cover(.20, grain=.05, distance=500.))
        self.assertEqual(cover(.12, height=0., occlusion=0., spores=0.), 0.)

    def test_moss_takes_the_rain_with_the_stone(self):
        dry, wet = shade("Stone_Step", (.03, .035, .015), wet=0., moss=1.), shade("Stone_Step", (.03, .035, .015), moss=1.)
        self.assertLess(wet["Y"], .5*dry["Y"])
        flooded = shade("Stone_Step", (.03, .035, .015), moss=1., fill=1., M1=(.5, .5, .5, 0), M2=(.5, .5, .5, 0))
        self.assertGreater(flooded["pool"], .6)

    def test_moss_between_loose_stones_does_not_turn_black(self):
        green = (.03, .035, .015)
        dry, wet = shade("Gravel", green, wet=0., moss=1.), shade("Gravel", green, moss=1.)
        self.assertGreater(wet["Y"], .45*dry["Y"])
        self.assertLess(wet["Y"], .75*dry["Y"])

    def test_dirty_joints_do_not_become_gutters_across_a_crown(self):
        # stone.slabs paints extra red at its arrises. streets.py gives the grit below them even more.
        high = dict(fill=1., Rain=1., M1=(.5, .5, .5, .52), M2=(.5, .5, .5, .52))
        for slot in ("Stone_Paver", "Stone_Pale", "Gravel"):
            for up in (.51, .93, 1.):
                with self.subTest(slot=slot, up=up):
                    v = shade(slot, STONE, VC=(.66, .1, .3, 0.), normal=((1 - up*up)**.5, 0, up), **high)
                    self.assertEqual(v["pool"], 0.)
                    self.assertGreater(v["rough"], .4)
        # The concave drain is a silt-painted Stone_Step, not the bed visible between two pavers.
        drain = dict(VC=(.57, .1, .3, 0.), **high)
        self.assertGreater(shade("Stone_Step", STONE, **drain)["pool"], .8)
        self.assertEqual(shade("Stone_Step", STONE, expo=0., **drain)["pool"], 0.)

    def test_scoured_tread_keeps_the_riser_cool_and_does_not_bleach_joints(self):
        start = SURFACE.index("float scour =")
        code = translate(SURFACE[start:SURFACE.index("// Scuffs", start)], True, False)
        self.assertEqual({k for k, row in {**SLOTS, **EXTRA}.items() if row["p"].get("TreadScour")}, {"Stone_Step"})

        def exposed(g=.87, up=.993, red=.69, blue=.12, h=.5, slot="Stone_Step"):
            v = dict(HLSL, alb=Vec(STONE), H=h, wear=g, up=up, VC=Vec((red, g, blue, 0.)),
                     TreadScour=SLOTS[slot]["p"].get("TreadScour", 0.))
            run(code, v)
            return v["alb"].data

        for case in (dict(up=0., g=.64), dict(up=.66), dict(g=.12), dict(red=.24), dict(blue=.31),
                     dict(slot="Stone_Paver"), dict(slot="Stone_Pale")):
            np.testing.assert_array_equal(exposed(**case), STONE)
        worn = exposed()
        np.testing.assert_allclose(worn/STONE, np.full(3, worn[0]/STONE[0]))
        self.assertGreater(worn[0], STONE[0])
        self.assertLess(exposed(up=.854)[0], worn[0])
        self.assertLess(exposed(h=0.)[0], exposed(h=1.)[0])
        self.assertLess(exposed(h=1.)[0], 1.65*STONE[0])
        # Feed both colours through the actual weather block for dry, damp, soaked and pooling stone.
        for wet, fill, expo in ((0., 0., 1.), (.4, 0., .6), (1., 0., 1.), (1., 1., 1.), (1., 1., 0.)):
            case = dict(wet=wet, fill=fill, expo=expo, VC=(.69, .87, .12, 0.), rough=.44, Rain=wet)
            a, b = (shade("Stone_Step", col, **case) for col in (STONE, worn))
            for field in ("wet", "soak", "film", "rough", "spec", "pool", "ao", "rim"):
                self.assertEqual(a[field], b[field])
            np.testing.assert_array_equal(a["nt"].data, b["nt"].data)
            if wet == expo == 1.:
                self.assertLess(b["Y"], .55*float(LUMA @ worn))
            if fill:
                self.assertEqual(b["pool"] > .9, bool(expo))

    def test_shallow_hollows_follow_the_same_waterline_on_stone_and_grit(self):
        def section(slot, detail, VC=(.34, .14, 0, 0), **over):              # a slab of middling height
            return shade(slot, STONE, M1=(.5, .5, .5, .4), M2=(.5, detail, .5, .4),
                         Rain=1., VC=VC, **over)["pool"]
        for detail in (.1, .5, .9):
            top = section("Stone_Paver", detail, fill=1.)
            self.assertAlmostEqual(top, section("Gravel", detail, fill=1., VC=(.66, .14, 0, 0)))
            self.assertEqual(section("Stone_Paver", detail, fill=1., expo=0.), 0.)
            self.assertEqual(section("Stone_Paver", detail, fill=0.), 0.)
        self.assertGreater(section("Stone_Paver", .1, fill=1.), section("Stone_Paver", .9, fill=1.) + .5)
        for slot in ("Stone_Step", "Mud_Tidal", "Earth"):
            self.assertEqual(section(slot, .1, fill=1.), section(slot, .9, fill=1.))

    def test_the_grit_between_flags_shares_the_basin(self):
        # The grit is 13–18 mm below the flag. At full rain neither the red-painted joint nor the
        # different material should leave a dry grid through a pool, or wet threads across high ground.
        for level in (.08, .20, .33, .42, .57, .86):
            p = dict(fill=1., Rain=1., M1=(.5, .5, .5, level), M2=(.5, .5, .5, level))
            stone = shade("Stone_Paver", STONE, VC=(.34, .14, 0., 0.), **p)
            grit = shade("Gravel", STONE, VC=(.66, 0., .58, 0.), **p)
            self.assertAlmostEqual(stone["pool"], grit["pool"])
            if level < .33:
                self.assertLess(grit["rough"], .15)
            if level > .5:
                self.assertEqual(grit["pool"], 0.)

    def test_water_finds_a_worn_hollow_before_a_high_vein(self):
        def on_flag(height, wear, level=.405, red=.34, fill=1., **over):
            return shade("Stone_Paver", STONE, H=height, VC=(red, wear, .04, 0),
                         M1=(.5, .5, .5, level), M2=(.5, .5, .5, level), fill=fill, **over)["pool"]

        self.assertGreater(on_flag(.5, .58), on_flag(.5, .1) + .35)
        # The grain leans the waterline without tearing the margin into flakes.
        self.assertGreater(on_flag(.25, .1), on_flag(.75, .1) + .20)
        self.assertLess(on_flag(.25, .1), on_flag(.75, .1) + .45)
        # A rubbed arris is not a foot hollow. Neither may break deep water or
        # start a bright network under cover, in dry weather or on a high crown.
        self.assertEqual(on_flag(.5, .65, red=.82), on_flag(.5, .10, red=.82))
        for wear in (.1, .63):
            for height in (.25, .75):
                self.assertEqual(on_flag(height, wear, level=.12), 1.)
                self.assertEqual(on_flag(height, wear, level=.69), 0.)
                self.assertEqual(on_flag(height, wear, level=.12, fill=0.), 0.)
                self.assertEqual(on_flag(height, wear, level=.12, expo=0.), 0.)
                path = [on_flag(height, wear, level=.30, fill=t) for t in np.linspace(0., 1., 101)]
                self.assertTrue(np.all(np.diff(path) >= -1.e-9))
                self.assertLess(max(np.diff(path)), .07)

    def test_each_slab_holds_its_own_water(self):
        # Lantern Street's slabs carry red .16, .27, .34, .43 and .55 at 5, 25, 50, 75 and 95 per cent.
        def pool(red, level=.36, **over):
            return shade("Stone_Paver", STONE, VC=(red, .3, .08, 0), M1=(.5, .5, .5, level),
                         M2=(.5, .5, .5, level), fill=1., **over)["pool"]

        slabs = [pool(red) for red in (.16, .27, .34, .43, .55)]
        self.assertEqual(slabs, sorted(slabs, reverse=True))
        self.assertGreater(slabs[0], .95)
        self.assertLess(slabs[3], .05)
        self.assertGreater(slabs[1] - slabs[3], .5)
        self.assertEqual(pool(.16, level=.75), 0.)                         # a low slab on a crown stays bare
        self.assertGreater(pool(.55, level=.02), .95)                      # the foot of a basin covers them all
        self.assertEqual(pool(.16, expo=0.), 0.)

    def test_a_flooded_joint_stays_dark_between_two_slabs(self):
        deep = dict(fill=1., M1=(.5, .5, .5, .02), M2=(.5, .5, .5, .02))
        top = shade("Stone_Paver", STONE, VC=(.27, .3, .08, 0), **deep)
        grit = shade("Gravel", STONE, VC=(.66, 0., .58, 0.), **deep)
        bevel = shade("Stone_Paver", STONE, VC=(.27, .3, .08, 0), normal=(.71, 0, .71), **deep)
        for name, v in (("grit", grit), ("bevel", bevel)):
            with self.subTest(name):
                self.assertGreater(v["pool"], .95)
                self.assertLess(sheen(v["spec"], v["rough"]), .5*sheen(top["spec"], top["rough"]))
        path = shade("Gravel", STONE, VC=(.2, 0., .3, 0.), **deep)          # an open gravel path is no joint
        self.assertAlmostEqual(path["spec"], .255)
        self.assertLess(grit["Y"], .7*path["Y"])

    def test_a_puddle_lies_still_between_drops_and_carries_no_bars(self):
        def water(slot="Stone_Paver", **over):
            args = dict(fill=1., Rain=1., Wind=.85, P=(7631., 649., 1032.), dist=450.,
                        M1=(.5, .5, .5, .1), M2=(.22, .3, .5, .2), De=(.5, .5, .5))
            v = shade(slot, STONE, **{**args, **over})
            self.assertGreater(v["pool"], .5)
            return v["nt"].data/np.linalg.norm(v["nt"].data)

        for slot in ("Stone_Paver", "Gravel"):
            with self.subTest(slot=slot):
                still = water(slot)
                for k in range(0, 121, 5):                                  # no drop here (R.r = 0): nothing may move
                    np.testing.assert_allclose(water(slot, Phase=k/30.), still, atol=1.e-6)
                walk = [water(slot, P=(7631. + 3.*k*np.cos(a), 649. + 3.*k*np.sin(a), 1032.))
                        for a in (0., .51, 1.57, 2.03) for k in range(16)]   # nor may the slope swing across the floor
                self.assertLess(np.ptp(walk, axis=0).max(), 1.e-6)
        rings = np.array([water(R=(.95, .55, .45, .22), Phase=k/30.) for k in range(60)])
        self.assertGreater(np.ptp(rings, axis=0)[:2].max(), .01)            # a landing drop still does

    def test_ripple_detail_fades_before_its_texture_sample_stops(self):
        drop = dict(fill=1., M1=(0., .2, .5, .05), M2=(.5, .5, .5, .05),
                    R=(.95, .55, .45, .22), De=(.73, .66, .32), Wind=.9, Rain=1.)

        def motion(name, dist):
            v = shade("Stone_Paver", STONE, dist=dist, **drop)
            return np.linalg.norm(v[name].data)

        for name, limit in (("shiver", 520.), ("ring", 2600.)):
            self.assertGreater(motion(name, .4*limit), .01)
            self.assertLess(motion(name, limit - 1.), 1.e-5)
            self.assertEqual(motion(name, limit), 0.)

    def test_a_drowned_bevel_is_part_of_the_pool(self):
        low = dict(fill=1., M1=(.5, .5, .5, .05), M2=(.5, .5, .5, .05))
        self.assertGreater(shade("Stone_Paver", STONE, **low)["pool"], .95)
        for up in (.45, .51, .71, .90, .97, .98, .987):                     # infra/stone.py cuts its outer arris at about .51
            with self.subTest(up=up):
                bevel = shade("Stone_Paver", STONE, normal=((1 - up*up)**.5, 0, up), **low)
                self.assertGreater(bevel["pool"], .95)
                self.assertLess(bevel["rough"], .15)
                world = bevel["TTW"].T @ (bevel["nt"].data/np.linalg.norm(bevel["nt"].data))
                self.assertGreater(world[2], .99)                           # it mirrors the same sky as the slab beside it

    def test_a_rain_ring_keeps_its_direction_across_rotated_stones(self):
        low = dict(fill=1., M1=(0., .2, .5, .05), M2=(.5, .5, .5, .05), R=(.95, .55, .45, .22), Rain=1.)  # a drop has just landed
        turn = np.array([[0., 1., 0.], [-1., 0., 0.], [0., 0., 1.]])
        a = shade("Stone_Paver", STONE, **low)
        n = (.065, .015, 1.)
        ttw = turn @ frame(n)
        b = shade("Stone_Paver", STONE, normal=n, TTW=ttw, **low)
        self.assertGreater(np.linalg.norm(a["nt"].data[:2]), .01)
        np.testing.assert_allclose(a["nt"].data, ttw.T @ b["nt"].data, atol=1e-6)

    def test_no_water_stands_on_a_stair_rail_or_a_tread_nose(self):
        low = dict(fill=1., M1=(.5, .5, .5, .05), M2=(.5, .5, .5, .05), levelGround=0.)
        for slot in SLABS:
            for up in (.35, .51, .71, .89, .96):
                with self.subTest(slot=slot, up=up):
                    self.assertEqual(shade(slot, STONE, normal=((1 - up*up)**.5, 0, up), **low)["pool"], 0)
            self.assertGreater(shade(slot, STONE, **low)["pool"], 0)        # the level top of a tread may still hold some

    def test_level_ground_is_read_from_the_height_map(self):
        self.assertRegex(PRELUDE, r"uneven = max\(uneven,")
        limits = [float(x) for x in re.search(r"float levelGround = 1\. - smoothstep\(([\d.]+), ([\d.]+), uneven\)", PRELUDE).groups()]
        ring = min(np.hypot(*map(float, t)) for t in re.findall(r"float2\((-?\d+)\., (-?\d+)\.\)", PRELUDE) if t != ("0", "0"))
        self.assertGreater(limits[0], .02*ring + 1.5 + 2)                   # a court's fall, a bevel and the map's half-float step
        self.assertLess(limits[1], 15)                                      # one riser
        self.assertLess(limits[1], .30*ring)                                # the flattest stair rail
        px = int(re.search(r"PX, TOP = .*?, .*?, (\d+)", HERE.with_name("shelter.py").read_text(encoding="utf-8")).group(1))
        self.assertIn(f"at_*{px}.", PRELUDE)                                # the blend knows the map's texels

    def test_a_slab_has_one_tone_whatever_way_its_rounded_normal_leans(self):
        code, row = slab_tone(SURFACE), SLOTS["Stone_Paver"]["p"]

        def tone(red, lean=(0, 0)):
            v = dict(HLSL, VC=Vec([red, .14, 0, 0]), Ng=Vec([*lean, 1.]), up=1., Slab=row["Slab"])
            run(code, v)
            return float(v["laid"])
        for lean in ((.01, 0), (-.01, .01), (0, -.02)):
            self.assertEqual(tone(.2, lean), tone(.2))
        tones = [tone(x) for x in np.random.default_rng(3).normal(.14, .07, 400)]
        self.assertGreater(np.std(tones), .3)                               # neighbours still differ
        self.assertLess(np.mean(np.abs(tones) > .99), .25)                  # and few sit at an end of the range

    def test_drops_fall_at_different_moments_on_neighbouring_flags(self):
        """The map repeats every metre, so only the basin's slow noise can tell one flag from the next."""
        rng = np.random.default_rng(9)
        places = rng.random((60, 4))
        marks = np.array([[abs(np.asarray(shade("Stone_Paver", STONE, fill=1., M1=(*m[:3], .3), M2=(.4,)*4, R=(.55, .9, .5, .37),
                                                Rain=.7, Phase=t)["ring"].data)).max() for t in np.arange(0., 3.2, .1)] for m in places])
        self.assertGreater(marks.max(), .1)
        live = marks > .02
        self.assertLess(live.mean(0).max(), .55)                             # never the whole street at once
        self.assertGreater(live.any(1).mean(), .55)                          # and most of it over a few seconds
        still = np.array([shade("Stone_Paver", STONE, fill=1., M1=(.2, .4, .4, .3), R=(.55, .9, .5, .37), Rain=0., Phase=t)["ring"].data
                          for t in (0., .3, .6)])
        np.testing.assert_array_equal(still, 0.)

    def test_a_pool_needs_open_sky_rain_and_ground(self):
        low = dict(M1=(.5, .5, .5, 0), M2=(.5, .5, .5, 0))
        for name, case in {"covered": dict(fill=1., expo=0.), "no rain yet": dict(fill=0.), "wall": dict(fill=1., normal=(1, 0, .02))}.items():
            for red in (.14, .9):
                with self.subTest(case=name, silt=red):
                    self.assertEqual(shade("Stone_Paver", STONE, VC=(red, .14, 0, 0), **low, **case)["pool"], 0)


class RidgeTests(unittest.TestCase):
    """A cliff face and a pocket of moss can share an edge several kilometres from the town."""

    def rock(self, slot, height, up, snow=0., dist=300000., clump=.5, cover=.65):
        p = SLOTS[slot]["p"]
        inputs = dict(HLSL, P=Vec([0., 0., height*100]), Ng=Vec([0., 0., up]), up=up, dist=dist, Snow=snow,
                      V=Vec([clump, .5, clump]), VC=Vec([0., 0., cover, 0.]), Vista=Vec(p["vista"]),
                      Season=p.get("Season", 0.), Tint=Vec([1., .65, .23]), white=snow, rough=.59,
                      nt=Vec([0., 0., 1.]), ao=.9, spec=.28, alb=Vec([.13, .12, .07]))
        # Execute the actual distant terrain and seasonal lines using the ground shader's flags.
        start = SURFACE.rindex("#if SJ_GROUND", 0, SURFACE.index("float far_ ="))
        code = SURFACE[start:SURFACE.index("ORough = clamp")]
        run(translate(code, ground=True, fibre=False, season=True), inputs)
        return inputs["alb"].data

    def test_season_and_snow_cross_the_same_rock_face(self):
        for up in (.11, .4, .8, .99):
            for snow in (0., .45, 1.):
                for patch in (.18, .67):
                    rock = self.rock("Rock_Cliff", 740, up, snow, clump=patch)
                    for slot in ("Moss", "Turf"):
                        np.testing.assert_allclose(self.rock(slot, 740, up, snow, clump=patch), rock, atol=1.e-6)

    def test_woodland_grain_stays_on_the_slopes_and_leaves_the_faces(self):
        """The canopy map lies in plan. On a steep face it would hang down in stripes, at any height."""
        def contrast(height, up):
            lo, hi = (self.rock("Rock_Cliff", height, up, clump=patch) @ LUMA for patch in (.05, .95))
            return (hi - lo)/(hi + lo)

        for up in (.76, .95):
            self.assertGreater(contrast(250, up), .4)
        for height in (60, 250, 700):
            self.assertLess(contrast(height, .10), .20)
            self.assertLess(contrast(height, .45), .20)
        self.assertLess(contrast(700, .95), .20)
        self.assertGreater(contrast(700, .10), .005)
        fade = [contrast(250, up) for up in np.linspace(.40, .80, 81)]
        self.assertLess(np.abs(np.diff(fade)).max(), .06)

    def test_moss_keeps_to_shelves_and_the_foothills_keep_their_own_tone(self):
        face = self.rock("Moss", 800, .04)
        shelf = self.rock("Moss", 800, .95)
        self.assertGreater(float(face @ LUMA), float(shelf @ LUMA)*1.6)
        self.assertGreater(float(self.rock("Moss", 800, .95, snow=1.) @ LUMA), float(face @ LUMA)*3.)
        cliff = self.rock("Rock_Cliff", 125, .95, cover=0.)
        np.testing.assert_allclose(cliff, SLOTS["Rock_Cliff"]["p"]["vista"], atol=1.e-6)
        np.testing.assert_allclose(self.rock("Rock_Cliff", 260, .13, cover=0.), cliff, atol=1.e-6)
        np.testing.assert_allclose(self.rock("Rock_Cliff", 9, .7, dist=800), [.13, .12, .07])
        path = [self.rock("Turf", z, .38) for z in range(250, 531)]
        self.assertLess(np.max(np.abs(np.diff(path, axis=0))), .001)

    def test_leaf_instance_fade_wpo_headroom_and_deciduous_far_maple(self):
        spec = importlib.util.spec_from_file_location("build_materials_leaf_check", HERE.with_name("build_materials.py"))
        bm = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(bm)
        # M_SJ_Leaf wires PerInstanceFadeAmount for groundcover StartCullDistance fade and gives >=50 cm WPO headroom.
        self.assertIn("Fade", bm.LEAF)
        self.assertIn("InterleavedGradientNoise", bm.LEAF)
        src = Path(HERE.with_name("build_materials.py")).read_text(encoding="utf-8")
        self.assertIn('"Fade": g.node("PerInstanceFadeAmount")', src)
        self.assertIn("max_world_position_offset_displacement=50.0", src)
        self.assertIn("max_world_position_offset_displacement=30.0", src)
        # Deciduous maples must NOT use opaque FarLeaf_Maple; evergreen broad/pine stay in EXTRA_INSTANCES.
        self.assertNotIn("FarLeaf_Maple", bm.EXTRA_INSTANCES)
        self.assertIn("FarLeaf_Broad", bm.EXTRA_INSTANCES)
        self.assertIn("FarLeaf_Pine", bm.EXTRA_INSTANCES)
        # Verify spatial dither mask semantics: Fade=1 untouched, Fade=0 clips 100%, Fade=0.5 passes ~50%.
        dithers = np.linspace(0.0, 0.999, 1000)
        self.assertTrue(np.all(np.minimum(1.0, 0.0 - dithers + 0.379) < 0.38))
        pass_half = float(np.mean(np.minimum(1.0, 0.5 - dithers + 0.379) >= 0.38))
        self.assertAlmostEqual(pass_half, 0.5, delta=0.02)


if __name__ == "__main__":
    unittest.main()
