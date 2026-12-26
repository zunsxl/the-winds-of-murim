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


def translate(text, ground, fibre):
    """The weather lines as Python. The section holds only declarations, assignments and #if blocks."""
    text = re.sub(r"//[^\n]*", "", text).replace("(MaterialFloat3x3)Parameters.TangentToWorld", "TTW")
    flags = {"SJ_GROUND": ground, "SJ_FIBRE": fibre, "SJ_CORE": False, "SJ_SEASON": False}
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
    code = []
    for statement in " ".join(body).split(";"):
        statement = " ".join(statement.split())
        declared = re.match(r"float[234]?\s+(?=\w+\s*=)", statement)
        code += split(statement[declared.end():]) if declared else [statement]
    return ast.parse("\n".join(filter(None, code))).body


OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}


def value(node, names):
    """Work out one expression. Only the arithmetic, swizzles and calls that the shader lines use are known."""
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
    if isinstance(node, ast.Call) and not node.keywords:
        return names[node.func.id](*(value(a, names) for a in node.args))
    raise ValueError(f"unexpected shader expression: {ast.unparse(node)}")


def run(lines, names):
    """Carry out the translated assignments, one after the other."""
    for line in lines:
        result = value(line.value, names)
        target = line.targets[0] if isinstance(line, ast.Assign) else line.target
        if isinstance(line, ast.AugAssign):
            result = OPS[type(line.op)](value(target, names), result)
        if isinstance(target, ast.Attribute):
            setattr(value(target.value, names), target.attr, result)
        else:
            names[target.id] = result


KERNEL, PRELUDE, SURFACE = kernel()
CODE = {k: translate(KERNEL, *k) for k in ((True, False), (False, True), (False, False))}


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
             expo=expo, thread=.3, mk=moss, damp=0., laid=0., levelGround=1., dist=800., Wet=wet, Puddle=fill, Rain=0., Phase=0., Wind=0.,
             Porous=p["Porous"], Spec=p["Spec"], Film=p.get("Film", 1), Metal=p.get("Metal", 0), PuddleGain=p["PuddleGain"], Slab=p.get("Slab", 0), laidStone=min(p.get("Slab", 0)*1.2, 1))
    if row["master"] not in ("Ground", "Blend"):                            # build_materials.surface() hands these to ground shaders only
        for k in ("R", "Puddle", "Phase", "Wind", "Slab", "Film", "PuddleGain"):
            del v[k]
    for k, x in over.items():
        v[k] = Vec(x) if np.ndim(x) else x
    run(CODE[row["master"] in ("Ground", "Blend"), row["master"] in ("Cloth", "Hung")], v)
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

    def test_moss_takes_the_rain_with_the_stone(self):
        dry, wet = shade("Stone_Step", (.03, .035, .015), wet=0., moss=1.), shade("Stone_Step", (.03, .035, .015), moss=1.)
        self.assertLess(wet["Y"], .5*dry["Y"])
        flooded = shade("Stone_Step", (.03, .035, .015), moss=1., fill=1., M1=(.5, .5, .5, 0), M2=(.5, .5, .5, 0))
        self.assertGreater(flooded["pool"], .6)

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

    def test_a_pool_needs_open_sky_rain_and_ground(self):
        low = dict(M1=(.5, .5, .5, 0), M2=(.5, .5, .5, 0))
        for name, case in {"covered": dict(fill=1., expo=0.), "no rain yet": dict(fill=0.), "wall": dict(fill=1., normal=(1, 0, .02))}.items():
            for red in (.14, .9):
                with self.subTest(case=name, silt=red):
                    self.assertEqual(shade("Stone_Paver", STONE, VC=(red, .14, 0, 0), **low, **case)["pool"], 0)


if __name__ == "__main__":
    unittest.main()
