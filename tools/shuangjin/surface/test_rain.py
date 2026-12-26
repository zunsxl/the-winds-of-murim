"""Run the weather part of the shader itself in numpy, and check what rain does to stone, cloth, moss and drowned edges.

The HLSL text is read from build_materials.SURFACE, so a change there is tested without an editor.
"""
import importlib.util
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import Mock, patch

import numpy as np

HERE = Path(__file__)
ROOT = HERE.parents[3]
ROOT in map(Path, sys.path) or sys.path.insert(0, str(ROOT))
from tools.shuangjin.surface.slots import SLOTS                            # noqa: E402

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
    max=fn(np.maximum), min=fn(np.minimum), frac=fn(lambda x: x - np.floor(x)), sin=fn(np.sin), dot=fn(np.dot),
    normalize=fn(lambda v: v/np.linalg.norm(v)), mul=fn(lambda m, v: m @ v),
    float2=lambda *a: Vec(np.hstack([raw(x) for x in a])), float3=lambda *a: Vec(np.hstack([raw(x) for x in a])))


def kernel():
    spec = importlib.util.spec_from_file_location("build_materials", HERE.with_name("build_materials.py"))
    m = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"unreal": Mock()}), patch.object(sys, "path", sys.path.copy()):
        spec.loader.exec_module(m)
    text = m.SURFACE
    return text[text.index(START):text.index(END)]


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
    return compile("\n".join(filter(None, code)), "weather", "exec")


KERNEL = kernel()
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
             expo=expo, thread=.3, mk=moss, damp=0., laid=0., dist=800., Wet=wet, Puddle=fill, Rain=0., Phase=0., Wind=0.,
             Porous=p["Porous"], Spec=p["Spec"], Film=p.get("Film", 1), PuddleGain=p["PuddleGain"], Slab=p.get("Slab", 0))
    for k, x in over.items():
        v[k] = Vec(x) if np.ndim(x) else x
    exec(CODE[row["master"] in ("Ground", "Blend"), row["master"] in ("Cloth", "Hung")], v)
    v["Y"] = float(LUMA @ v["alb"].data)
    return v


STONE = (.094, .095, .089)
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

    def test_silver_is_a_small_broken_share_of_a_plain_slab_and_more_of_a_polished_track(self):
        rng = np.random.default_rng(5)
        share = {}
        for name, polish in (("plain", .14), ("track", .42)):
            films = [shade("Stone_Paver", STONE, M1=rng.random(4), M2=rng.random(4), H=rng.random(), VC=(.14, polish, 0, 0))["film"]
                     for _ in range(1500)]
            share[name] = np.mean(np.array(films) > .3)
        self.assertLess(share["plain"], .15)
        self.assertGreater(share["track"], 1.5*share["plain"])
        self.assertLess(share["track"], .75)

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

    def test_a_pool_needs_open_sky_rain_and_ground(self):
        low = dict(M1=(.5, .5, .5, 0), M2=(.5, .5, .5, 0))
        for name, case in {"covered": dict(fill=1., expo=0.), "no rain yet": dict(fill=0.), "wall": dict(fill=1., normal=(1, 0, .02))}.items():
            for red in (.14, .9):
                with self.subTest(case=name, silt=red):
                    self.assertEqual(shade("Stone_Paver", STONE, VC=(red, .14, 0, 0), **low, **case)["pool"], 0)


if __name__ == "__main__":
    unittest.main()
