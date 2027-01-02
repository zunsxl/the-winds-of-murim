"""Check the load cuts and exposed surfaces without running Unreal or changing an asset."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_fits  # noqa: E402
import resident_loads as loads  # noqa: E402


# Corners from the delivered R2 FBXs, in the game's axes and UV convention.
# Model, expected omission, slot, Rest.xyz, Main.xy, Detail.xy. Include the
# garments that support a load, and neighbours that share a slot or position.
CORNERS = (
    (2, 1, 10, 18.2751, 19.662, 77.4447, -0.9365, 0.2133, -1.7981, -0.5104),  # Polished splicing fid
    (2, 1, 7, 9.7552, 12.2682, 105.5757, 0.0, 1.0, 2.3054, -1.4622),  # Fid strap
    (2, 0, 8, 14.8933, 0.5142, 144.953, 0.0, 1.0, 1.5385, -4.8003),  # Shoulder coil
    (3, 1, 1, -8.7462, 23.0427, 99.2335, 0.0, 1.0, 0.0, 1.0),  # Peg bundle
    (3, 0, 10, -69.0876, -4.0126, 103.1066, 0.7943, 1.8494, 1.5251, 2.6309),  # Bent ash haft
    (3, 0, 12, -14.6603, 16.4885, 91.1763, -0.0558, 1.0, 1.5727, -4.8903),  # Apron rivet 1
    (4, 1, 2, 18.7642, -11.453, 86.6446, 0.664, 0.0342, 1.1288, -0.6418),  # Cloth covered knife case
    (4, 1, 7, 14.3748, 3.8683, 103.431, 0.0, 1.0, 2.4081, -5.1354),  # Knife strap
    (4, 0, 2, -68.3091, -6.0909, 127.6567, -0.7278, 1.6734, -1.2373, 2.1449),  # Oiled dispatch
    (5, 1, 9, -1.286, 25.1138, 79.0473, -2.2647, 0.2513, -2.5139, 0.169),  # belt_l/Lacquer sample caddy
    (5, 1, 8, -3.1099, 22.3849, 92.9393, 0.0, 1.0, 3.664, -0.5792),  # Caddy cord hanger
    (5, 1, 8, -3.1724, 23.2232, 93.0288, 0.0, 1.0, 6.53, -4.888),  # Caddy cord knot
    (5, 1, 8, -3.045, 22.491, 92.7911, 0.0, 1.0, 2.2828, -5.3525),  # Caddy cord rib
    (5, 0, 8, -0.9523, 18.171, 102.3858, 0.0, 1.0, 3.4048, -2.332),  # Sash cord tail
    (5, 0, 7, -65.9169, 14.6368, 112.5862, -2.3418, 1.6217, -2.5995, 1.6901),  # belt_r/Shouldered tea lid
    (7, 1, 10, 1.9204, -18.3474, 102.4405, 0.9027, 0.9041, 1.7332, 0.8159),  # Stirring paddle
    (7, 1, 8, 0.057, -16.9283, 121.0812, 0.0, 1.0, 6.53, -4.888),  # Stick lashing
    (7, 0, 10, -15.6694, -11.9996, 122.2262, 6.366, 0.2692, 12.2226, -0.4031),  # Carrying bar
    (7, 0, 8, -13.9296, -11.1666, 122.1207, 0.0, 1.0, 1.1347, -4.9279),  # Yoke rope hitch
    (9, 1, 7, 19.0079, -15.5061, 115.1718, 0.0, 1.0, 3.4048, -2.332),  # Document case
    (9, 1, 7, 19.6813, -10.152, 111.3853, 0.0, 1.0, 1.4611, -0.9807),  # Case strap turned end
    (9, 1, 12, 27.9841, -2.0482, 86.1639, 0.0, 1.0, 6.5956, -3.344),  # Document case hoop
    (9, 0, 7, 14.858, -2.4578, 111.2, 0.0, 1.0, -0.5996, 1.0),  # Office belt
    (9, 0, 12, 1.3953, 16.6038, 108.1283, 0.224, 1.1082, 5.6462, -1.809),  # Belt clasp
    (10, 1, 2, 9.9518, 14.5977, 108.5964, 0.6099, 1.814, 1.0368, 2.3838),  # Rolled manifest
    (10, 0, 10, -8.9198, 15.1086, 89.9645, -0.7237, 1.4448, -1.3895, 1.854),  # Bamboo brush keeper
    (12, 1, 1, -17.0119, 8.7675, 101.3671, 0.0, 1.0, 0.0, 1.0),  # Tally cord
    (12, 0, 10, 58.7127, 21.0353, 122.1007, 0.3985, -4.096, 0.7652, -8.7844),  # Abacus rod
    (13, 1, 13, -74.1199, 1.0872, 113.3283, -1.2641, 2.5208, -1.4032, 2.688),  # Porcelain belly
    (13, 1, 2, -70.9228, 6.1513, 106.7144, -1.0223, 1.717, -1.7379, 2.2188),  # Bail binding
    (13, 1, 13, -77.7028, -8.449, 105.9532, 0.5703, -0.5342, 0.633, -0.703),  # Cup
    (13, 0, 9, -76.2663, -1.3502, 111.711, 0.0156, 0.0865, 0.0174, -0.014),  # Tray
    (13, 0, 12, -88.1575, -6.7999, 102.3348, 0.0, 1.0, 0.0, 1.0),  # Rim
    (14, 1, 7, -16.0526, 17.1712, 96.2749, 8.2506, 2.1224, 9.1582, 2.2458),  # Tool sheath
    (14, 1, 11, -12.7487, 20.732, 101.8494, 0.0, 1.0, 0.0, 1.0),  # Scissor bow
    (14, 0, 12, -15.6811, 4.098, 107.2114, 0.1221, 0.6701, 3.7861, -0.9092),  # Hip ring
    (17, 0, 7, 8.512, -20.5975, 112.6097, 0.7509, -1.1968, 0.8335, -1.4384),  # Fruit covers the solid top
    (17, 0, 10, 3.0224, -13.3138, 113.2723, 0.8906, 0.8518, 1.71, 0.7155),  # Cut spur
    (17, 0, 7, -61.5014, 13.5944, 103.4289, -0.1691, -0.8901, -0.1877, -1.098),  # Offered fruit
    (17, 0, 10, -12.592, -21.7583, 110.041, 0.2211, -0.9229, 0.4245, -2.692),  # Upper rim, LOD2
    (18, 1, 4, -17.5805, 13.38, 95.0323, -1.1886, 1.9119, -1.8066, 2.386),  # belt_r/Spun yarn
    (18, 1, 7, -11.1589, 11.4592, 99.1663, 0.0, 1.0, 6.5956, -3.344),  # Pouch loop
    (18, 0, 4, -66.1565, -2.0475, 128.5775, -0.9331, 0.2499, -1.4183, -0.1401),  # belt_l/Spun yarn
    (19, 1, 7, -15.4523, 20.7991, 94.7851, 8.3107, 1.8709, 9.2249, 1.9667),  # Leather tool roll
    (19, 0, 7, -13.6837, 13.6766, 97.7244, 0.0, 1.0, 0.4847, -4.1815),  # Hide apron
    (19, 0, 13, 67.3004, 9.5035, 124.6985, -1.7448, -0.1126, -1.9367, -0.235),  # Cracked celadon
    (21, 0, 2, 25.2526, 15.2636, 113.0763, 2.071, -9.6101, 2.2988, -10.7772),  # Low petal, LOD2
    (21, 0, 7, 23.6404, 3.5807, 105.8594, 1.9177, -8.8758, 2.1286, -9.9621),  # Leaf, LOD2
    (21, 0, 2, -80.0792, 13.5853, 114.5174, -0.9625, -10.2547, -1.0684, -11.4928),  # Held flower
    (21, 0, 2, 20.4759, 20.9514, 111.0506, 0.0, 1.0, 0.0, 1.0),  # Lip binding
    (22, 1, 9, 25.0411, 7.8036, 90.0912, -1.2972, -1.0578, -1.4399, -1.2841),  # Hanging cap
    (22, 1, 7, 13.421, 10.7679, 109.1459, 0.0, 1.0, 1.1347, -4.9279),  # Wine sash loop
    (22, 0, 12, -67.8364, -1.8483, 123.5736, -0.009, 2.6122, -0.0129, 3.3215),  # Shrine bell
)


class ResidentLoads(unittest.TestCase):
    def test_each_load_has_examples_on_both_sides(self):
        self.assertEqual(loads.MODELS, tuple(sorted(loads.DESCRIPTIONS)))
        self.assertEqual({m for m, hit, *_ in CORNERS if hit}, set(loads.MODELS))
        self.assertEqual({m for m, hit, *_ in CORNERS if not hit}, set(loads.MODELS) | {17, 21})
        self.assertTrue(all(loads.DESCRIPTIONS.values()))

    @unittest.skipUnless(check_fits.compiler(), "Windows SDK shader compiler unavailable")
    def test_shader_on_delivered_corners(self):
        # Compile the real node once. For a call with literal inputs DXC folds
        # each exported function to its scalar answer, with no GPU needed.
        shader = ["float mask(float Model, float Carry, float3 Rest, float2 Main, float2 Detail, float3 Dye, float Slot) {",
                  loads.code(), "}"]
        expected = {}
        for i, (model, hit, slot, x, y, z, u, v, du, dv) in enumerate(CORNERS):
            vertex = f"float3({x},{y},{z}),float2({u},{v}),float2({du},{dv}),0"
            for carry in (0, 1):
                name = f"probe_{i}_{carry}"
                expected[name] = hit * carry
                shader.append(f"export float {name}() {{return mask({model},{carry},{vertex},{slot});}}")
        for model in sorted(set(range(26)) - set(loads.MODELS)):
            name = f"base_{model}"
            expected[name] = 0
            shader.append(f"export float {name}() {{return mask({model},1,float3(-12,15,99),0,0,0,10);}}")
        # The creel loses its lining at LOD1. The fish stays at every level.
        shader.append("export float probe_fish() {return mask(6,1,float3(-1.8692,-28.9775,135.2073),0,0,0,7);}")
        shader.append("export float probe_other_slot() {return mask(7,1,float3(1.92,-18.347,102.44),0,0,0,0);}")
        expected.update(probe_fish=0, probe_other_slot=0)
        self.check_shader(shader, expected)

    @unittest.skipUnless(check_fits.compiler(), "Windows SDK shader compiler unavailable")
    def test_only_cleared_lacquer_and_exposed_coat_change(self):
        shader = [
            "float tray(float Model, float Carry, float Slot, float3 Rest, float Rough) {", loads.TRAY, "}",
            "float3 coat(float Model, float Carry, float3 Rest, float Cloth, float3 Ahead) {",
            "float3 Side=float3(1,0,0), Up=float3(0,1,0), N=float3(.8,0,.6);", loads.CHEST, "}",
        ]
        # Positions on two rubbed spots from the projected deck, then the central
        # underside and lip from the full and reduced FBXs. Keep some variation.
        shader.extend([
            "static const float3 spot=float3(-75.6802,-6.2896,107.9437);",
            "static const float3 ridge=float3(-11.0484,6.295,147.3263);",
            "static const float3 front=float3(0,0,1), oldN=float3(.8,0,.6);",
        ])
        checks = {
            "rub": ".54 < tray(13,1,9,spot,.736) && tray(13,1,9,spot,.736) < .58",
            "rub2": "tray(13,1,9,float3(-81.8903,-2.2234,109.2637),.743) < .58",
            "brush": ".46 < tray(13,1,9,spot,.46) && tray(13,1,9,spot,.46) < .54",
            "underside": "tray(13,1,9,float3(-76.9566,-1.5547,111.4109),.73) == .73",
            "underside_far": "tray(13,1,9,float3(-76.6581,-1.3545,111.6156),.73) == .73",
            "lip": "tray(13,1,9,float3(-87.0477,-8.1053,101.9514),.73) == .73",
            "brass": "tray(13,1,12,spot,.73) == .73",
            "loaded": "tray(13,0,9,spot,.73) == .73",
            "caddy": "tray(5,1,9,spot,.73) == .73",
            "ridge": "abs(coat(9,1,ridge,1,front).x) < .3 && abs(length(coat(9,1,ridge,1,front))-1) < .001",
            "ridge_far": "abs(coat(9,1,float3(-10.9974,6.4381,147.0776),1,front).x) < .3",
            "strap": "all(coat(9,0,ridge,1,front) == oldN)",
            "skin": "all(coat(9,1,ridge,0,front) == oldN)",
            "back": "all(coat(9,1,float3(-11,-6,147),1,front) == oldN)",
            "collar": "all(coat(9,1,float3(-5,4,149),1,front) == oldN)",
            "neighbour": "all(coat(10,1,ridge,1,front) == oldN)",
            "original": "all(coat(0,0,ridge,1,front) == oldN) && tray(0,0,9,spot,.73) == .73",
        }
        shader.extend(f"export float probe_{key}() {{ return {check}; }}" for key, check in checks.items())
        self.check_shader(shader, {f"probe_{key}": 1 for key in checks})

    def check_shader(self, shader, expected):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "loads.hlsl"
            path.write_text("\n".join(shader), encoding="utf8")
            run = subprocess.run([check_fits.compiler(), "-T", "lib_6_3", "-O3", "-Fo", path.with_suffix(".o"),
                                  "-Fc", path.with_suffix(".asm"), path], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            listing = path.with_suffix(".asm").read_text(encoding="utf8")
        folded = re.findall(r"define float [^\n]*?((?:probe|base)_\w+)[^\n]*\n\s*ret float (\S+)", listing)
        actual = {name: float(value) for name, value in folded}
        for name, want in expected.items():
            with self.subTest(probe=name):
                self.assertEqual(actual.get(name), want)


if __name__ == "__main__":
    unittest.main()
