"""Comprehensive unit tests for verification_visual_checks.py (image, sidecar, lighting, and parity invariants)."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent
RELEASE_SCRIPTS = SCRIPTS_DIR.parents[1] / "release-pipeline" / "scripts"
for _folder in (SCRIPTS_DIR, RELEASE_SCRIPTS):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

import release_pipeline_flow as flow  # noqa: E402
import verification_visual_checks as vc  # noqa: E402

HAS_PILLOW = importlib.util.find_spec("PIL") is not None


def _good_game_meta(
    *,
    preset: str = "epic",
    run_id: str = "a" * 32,
    cond: str = "noon",
    **overrides: Any,
) -> dict[str, Any]:
    label, width, height = vc.PRESETS[preset]
    occlusion = dict(zip(vc.OCCLUSION_KEYS, vc.OCCLUSION_EXPECTED[label]))
    base: dict[str, Any] = {
        "schemaVersion": 1,
        "runId": run_id,
        "frameId": 100,
        "captureMethod": "offscreenViewport",
        "observedBackbufferWidth": width,
        "observedBackbufferHeight": height,
        "effectivePreset": label,
        "scalabilityLevel": vc.SCALABILITY_LEVELS[preset],
        "renderScalePct": 100,
        "activeUpscalerRenderer": "TSR",
        "occlusion": occlusion,
        "lensBlocked": False,
        "nearPlaneHitDistanceCm": 500.0,
        "ev100": 9.5 if cond != "night" else 3.2,
        "sunSimDeg": 55.0 if cond == "noon" else (-22.0 if cond == "night" else (15.0 if cond == "dawn" else 8.0)),
        "sunLux": 90000.0 if cond == "noon" else 0.0,
        "lampWeight": 1.0 if cond == "night" else 0.0,
        "wetness": 0.85 if cond == "rain" else 0.0,
        "weather": {"state": {
            "noon": "Clear", "rain": "Rain", "night": "Clear", "snow": "Snow",
            "mist": "OvercastMist", "dawn": "Clear", "dusk": "Clear",
        }.get(cond, "Clear")},
        "naniteAsyncBusy": False,
        "wantingTextures": 0,
    }
    base.update(overrides)
    return base


class VisualChecksTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_wrong_occlusion_settings_covers_epic_low_and_unknown(self) -> None:
        epic_ok = dict(zip(vc.OCCLUSION_KEYS, vc.OCCLUSION_EXPECTED["Epic"]))
        low_ok = dict(zip(vc.OCCLUSION_KEYS, vc.OCCLUSION_EXPECTED["Low"]))
        self.assertEqual(vc.wrong_occlusion_settings(epic_ok, "Epic"), [])
        self.assertEqual(vc.wrong_occlusion_settings(low_ok, "Low"), [])
        self.assertEqual(vc.wrong_occlusion_settings({}, "Custom"), [])

        bad_low = {**low_ok, "r.Lumen.DiffuseIndirect.Allow": 1, "r.LightMaxDrawDistanceScale": 0.99}
        issues = vc.wrong_occlusion_settings(bad_low, "Low")
        self.assertEqual(len(issues), 2)
        self.assertIn("r.Lumen.DiffuseIndirect.Allow", issues[0])
        self.assertIn("r.LightMaxDrawDistanceScale", issues[1])

    def test_luma_percentile_edge_cases(self) -> None:
        self.assertEqual(vc._luma_percentile([0] * 256, 0.95), 0.0)
        hist = [0] * 256
        hist[10] = 95
        hist[200] = 5
        self.assertEqual(vc._luma_percentile(hist, 0.95), 10.0)
        self.assertEqual(vc._luma_percentile(hist, 0.96), 200.0)
        self.assertEqual(vc._luma_percentile([1], 2.0), 255.0)

    @unittest.skipUnless(HAS_PILLOW, "needs Pillow")
    def test_image_evaluation_catches_unreadable_black_crushed_flat_whiteout_and_magenta(self) -> None:
        from PIL import Image

        corrupt = self.tmp / "corrupt.png"
        corrupt.write_bytes(b"not-a-png")
        info, f_corrupt = vc.evaluate_image_findings(corrupt, "corrupt", flow.make_finding)
        self.assertIsNone(info)
        self.assertEqual([f["check"] for f in f_corrupt], ["PT-PICTURE"])

        black = self.tmp / "black.png"
        Image.new("RGB", (64, 36), (0, 0, 0)).save(black)
        _, f_black = vc.evaluate_image_findings(black, "black", flow.make_finding)
        self.assertEqual([f["check"] for f in f_black], ["PT-BLACK"])

        # Crushed dark frame with tiny bright HUD corner (mean >= 2.0 would fool mean-only check, P95 < 8 catches it!).
        crushed_img = Image.new("RGB", (100, 100), (1, 1, 1))
        for y in range(20):
            for x in range(10):
                crushed_img.putpixel((x, y), (240, 240, 240))
        crushed = self.tmp / "crushed.png"
        crushed_img.save(crushed)
        _, f_crushed = vc.evaluate_image_findings(crushed, "crushed", flow.make_finding)
        self.assertEqual([f["check"] for f in f_crushed], ["PT-BLACK"])

        flat = self.tmp / "flat.png"
        Image.new("RGB", (64, 36), (120, 120, 120)).save(flat)
        _, f_flat = vc.evaluate_image_findings(flat, "flat", flow.make_finding)
        self.assertEqual([f["check"] for f in f_flat], ["PT-BLACK"])
        self.assertIn("flat colour", f_flat[0]["message"])

        whiteout_img = Image.new("RGB", (100, 100), (254, 254, 254))
        for y in range(10):
            for x in range(100):
                whiteout_img.putpixel((x, y), (40, 40, 40))
        whiteout = self.tmp / "whiteout.png"
        whiteout_img.save(whiteout)
        _, f_white = vc.evaluate_image_findings(whiteout, "whiteout", flow.make_finding)
        self.assertEqual([f["check"] for f in f_white], ["PT-EXPOSURE"])

        # Natural gradient with a magenta missing-shader patch (~10% of frame).
        grad = Image.linear_gradient("L").convert("RGB").resize((160, 90))
        for y in range(30):
            for x in range(50):
                grad.putpixel((x, y), (255, 0, 255))
        magenta = self.tmp / "magenta.png"
        grad.save(magenta)
        _, f_mag = vc.evaluate_image_findings(magenta, "magenta", flow.make_finding)
        self.assertEqual([f["check"] for f in f_mag], ["PT-SHADER"])

        good = self.tmp / "good.png"
        Image.linear_gradient("L").convert("RGB").save(good)
        stats, f_good = vc.evaluate_image_findings(good, "good", flow.make_finding)
        self.assertEqual(f_good, [])
        assert stats is not None
        self.assertEqual(len(stats["sha256"]), 64)

    def test_sidecar_integrity_catches_every_provenance_preset_lens_ev_and_streaming_defect(self) -> None:
        run_id = "f" * 32
        ok = _good_game_meta(preset="epic", run_id=run_id)
        self.assertEqual(
            vc.check_sidecar_integrity({"game": ok}, name="v__noon", file="/p.png", preset="epic",
                                       make_finding_fn=flow.make_finding, expected_run_id=run_id),
            [],
        )
        self.assertEqual(
            vc.check_sidecar_integrity(_good_game_meta(preset="low", run_id=run_id), name="v__noon", file="/p.png",
                                       preset="low", make_finding_fn=flow.make_finding, expected_run_id=run_id),
            [],
        )

        # Missing/empty sidecar -> PT-META
        missing = vc.check_sidecar_integrity(None, name="v__noon", file="/p.png", preset="epic",
                                             make_finding_fn=flow.make_finding, expected_run_id=run_id)
        self.assertEqual([f["check"] for f in missing], ["PT-META"])

        # Bad runId, captureMethod, backbuffer size, preset/scalability/scale/upscaler/occlusion, lens, ev100, nanite, textures
        broken = _good_game_meta(
            preset="epic",
            run_id="0" * 32,
            captureMethod="sceneCapture",
            observedBackbufferWidth=1280,
            observedBackbufferHeight=720,
            effectivePreset="Low",
            scalabilityLevel=0,
            renderScalePct=75,
            activeUpscalerRenderer="FSR",
            occlusion={"r.AOQuality": 0},
            lensBlocked=True,
            ev100=float("nan"),
            naniteAsyncBusy=True,
            wantingTextures=120,
        )
        found = vc.check_sidecar_integrity(
            broken, name="v__noon", file="/p.png", preset="epic", make_finding_fn=flow.make_finding, expected_run_id=run_id
        )
        checks = {f["check"] for f in found}
        self.assertEqual(checks, {"PT-CAPTURE", "PT-PRESET", "PT-CAMERA", "PT-EXPOSURE", "PT-STREAMING"})
        self.assertEqual(sum(1 for f in found if f["check"] == "PT-CAPTURE"), 3)
        self.assertEqual(sum(1 for f in found if f["check"] == "PT-STREAMING"), 2)

    def test_cross_frame_findings_catches_duplicates_lighting_failures_and_preset_divergence(self) -> None:
        pixels_bright = [(180, 170, 160)] * 10
        pixels_dark = [(30, 35, 50)] * 10
        pixels_rain = [(110, 115, 125)] * 10

        healthy = [
            {
                "file": "/epic_noon.png", "view": "tower", "condition": "noon", "preset": "epic",
                "stats": {"sha256": "111", "lumaMean": 150.0, "thumbPixels": pixels_bright},
                "meta": {"game": _good_game_meta(preset="epic", cond="noon")},
            },
            {
                "file": "/epic_night.png", "view": "tower", "condition": "night", "preset": "epic",
                "stats": {"sha256": "222", "lumaMean": 45.0, "thumbPixels": pixels_dark},
                "meta": {"game": _good_game_meta(preset="epic", cond="night")},
            },
            {
                "file": "/epic_rain.png", "view": "tower", "condition": "rain", "preset": "epic",
                "stats": {"sha256": "333", "lumaMean": 110.0, "thumbPixels": pixels_rain},
                "meta": {"game": _good_game_meta(preset="epic", cond="rain")},
            },
            {
                "file": "/low_noon.png", "view": "tower", "condition": "noon", "preset": "low",
                "stats": {"sha256": "444", "lumaMean": 140.0, "thumbPixels": pixels_bright},
                "meta": {"game": _good_game_meta(preset="low", cond="noon")},
            },
        ]
        self.assertEqual(vc.cross_frame_findings(healthy, flow.make_finding), [])

        # Duplicate SHA-256 + identical RGB across noon/night + night EV didn't drop + bad sun/lamp/wetness/weather + Low collapse
        broken = [
            {
                "file": "/a.png", "view": "tower", "condition": "noon", "preset": "epic",
                "stats": {"sha256": "dup", "lumaMean": 180.0, "thumbPixels": pixels_bright},
                "meta": {"game": _good_game_meta(preset="epic", cond="noon", sunSimDeg=5.0, ev100=8.0)},
            },
            {
                "file": "/b.png", "view": "tower", "condition": "night", "preset": "epic",
                "stats": {"sha256": "dup", "lumaMean": 180.0, "thumbPixels": pixels_bright},
                "meta": {"game": _good_game_meta(preset="epic", cond="night", sunSimDeg=15.0, lampWeight=0.1, ev100=8.5)},
            },
            {
                "file": "/c.png", "view": "shrine", "condition": "rain", "preset": "epic",
                "stats": {"sha256": "r1", "lumaMean": 110.0, "thumbPixels": pixels_rain},
                "meta": {"game": _good_game_meta(preset="epic", cond="rain", weather={"state": "Clear"}, wetness=0.0)},
            },
            {
                "file": "/d.png", "view": "shrine", "condition": "snow", "preset": "epic",
                "stats": {"sha256": "s1", "lumaMean": 130.0, "thumbPixels": pixels_bright},
                "meta": {"game": _good_game_meta(preset="epic", cond="snow", weather={"state": "Clear"})},
            },
            {
                "file": "/e.png", "view": "shrine", "condition": "mist", "preset": "epic",
                "stats": {"sha256": "m1", "lumaMean": 120.0, "thumbPixels": pixels_dark},
                "meta": {"game": _good_game_meta(preset="epic", cond="mist", weather={"state": "Clear"})},
            },
            {
                "file": "/f.png", "view": "tower", "condition": "noon", "preset": "low",
                "stats": {"sha256": "l1", "lumaMean": 40.0, "thumbPixels": pixels_dark},
                "meta": {"game": _good_game_meta(preset="low", cond="noon")},
            },
            {
                "file": "/w1.png", "view": "walk-02-start", "condition": "walk", "preset": "epic",
                "stats": {"sha256": "walkdup", "lumaMean": 100.0},
                "meta": {},
            },
            {
                "file": "/w2.png", "view": "walk-03-walk", "condition": "walk", "preset": "epic",
                "stats": {"sha256": "walkdup", "lumaMean": 100.0},
                "meta": {},
            },
        ]
        found = vc.cross_frame_findings(broken, flow.make_finding)
        checks = {f["check"] for f in found}
        self.assertEqual(checks, {"PT-FROZEN", "PT-LIGHTING", "PT-PRESET"})
        self.assertEqual(sum(1 for f in found if f["check"] == "PT-FROZEN"), 2)
        self.assertGreaterEqual(sum(1 for f in found if f["check"] == "PT-LIGHTING"), 7)
        self.assertEqual(vc._mean_rgb_diff([], []), 0.0)

    def test_sheltered_interior_night_lantern_ev_shift(self) -> None:
        pixels_noon = [(110, 110, 110)] * 16
        pixels_night = [(160, 120, 70)] * 16
        healthy_interior = [
            {
                "file": "/th_noon.png", "view": "teahouse-interior", "condition": "noon", "preset": "epic",
                "stats": {"sha256": "tn1", "lumaMean": 110.0, "thumbPixels": pixels_noon},
                "meta": {"game": _good_game_meta(preset="epic", cond="noon", sheltered=True, ev100=-3.39)},
            },
            {
                "file": "/th_night.png", "view": "teahouse-interior", "condition": "night", "preset": "epic",
                "stats": {"sha256": "tn2", "lumaMean": 130.0, "thumbPixels": pixels_night},
                "meta": {"game": _good_game_meta(preset="epic", cond="night", sheltered=True, ev100=-1.86)},
            },
        ]
        self.assertEqual(vc.cross_frame_findings(healthy_interior, flow.make_finding), [])

        stuck_interior = [
            healthy_interior[0],
            {
                "file": "/th_night_stuck.png", "view": "teahouse-interior", "condition": "night", "preset": "epic",
                "stats": {"sha256": "tn3", "lumaMean": 125.0, "thumbPixels": pixels_night},
                "meta": {"game": _good_game_meta(preset="epic", cond="night", sheltered=True, ev100=-3.30)},
            },
        ]
        found = vc.cross_frame_findings(stuck_interior, flow.make_finding)
        self.assertEqual([f["check"] for f in found], ["PT-LIGHTING"])
        self.assertIn("barely shifted", found[0]["message"])

    def test_sidecar_integrity_fails_closed_on_missing_or_malformed_required_fields(self) -> None:
        run_id = "c" * 32
        cases: list[tuple[str, dict[str, Any], str]] = [
            ("missing captureMethod", {"captureMethod": None}, "PT-CAPTURE"),
            ("missing backbuffer dims", {"observedBackbufferWidth": None}, "PT-CAPTURE"),
            ("bool backbuffer dim", {"observedBackbufferHeight": True}, "PT-CAPTURE"),
            ("missing effectivePreset", {"effectivePreset": None}, "PT-PRESET"),
            ("bool scalabilityLevel", {"scalabilityLevel": True}, "PT-PRESET"),
            ("missing renderScalePct", {"renderScalePct": None}, "PT-PRESET"),
            ("nan renderScalePct", {"renderScalePct": float("nan")}, "PT-PRESET"),
            ("missing upscaler", {"activeUpscalerRenderer": None}, "PT-PRESET"),
            ("missing occlusion dict", {"occlusion": None}, "PT-PRESET"),
            ("missing lensBlocked", {"lensBlocked": None}, "PT-META"),
            ("non-bool lensBlocked", {"lensBlocked": 0}, "PT-META"),
            ("missing ev100", {"ev100": None}, "PT-EXPOSURE"),
            ("inf ev100", {"ev100": float("inf")}, "PT-EXPOSURE"),
            ("bool ev100", {"ev100": True}, "PT-EXPOSURE"),
        ]
        for label, patch, expected_check in cases:
            with self.subTest(case=label):
                meta = _good_game_meta(preset="epic", run_id=run_id)
                for key, value in patch.items():
                    if value is None:
                        meta.pop(key, None)
                    else:
                        meta[key] = value
                found = vc.check_sidecar_integrity(
                    meta, name="v__noon", file="/p.png", preset="epic",
                    make_finding_fn=flow.make_finding, expected_run_id=run_id,
                )
                self.assertEqual([f["check"] for f in found], [expected_check])

    def test_dawn_dusk_missing_lighting_fields_and_ev_parity_fail_closed(self) -> None:
        p1 = [(140, 120, 100)] * 16
        p2 = [(90, 80, 110)] * 16
        p3 = [(50, 50, 60)] * 16
        healthy_twilight = [
            {
                "file": "/dawn.png", "view": "tower", "condition": "dawn", "preset": "epic",
                "stats": {"sha256": "d1", "lumaMean": 120.0, "thumbPixels": p1},
                "meta": {"game": _good_game_meta(preset="epic", cond="dawn", sunSimDeg=15.0)},
            },
            {
                "file": "/dusk.png", "view": "tower", "condition": "dusk", "preset": "epic",
                "stats": {"sha256": "d2", "lumaMean": 95.0, "thumbPixels": p2},
                "meta": {"game": _good_game_meta(preset="epic", cond="dusk", sunSimDeg=8.0)},
            },
        ]
        self.assertEqual(vc.cross_frame_findings(healthy_twilight, flow.make_finding), [])

        bad_dawn = [{
            "file": "/bad_dawn.png", "view": "tower", "condition": "dawn", "preset": "epic",
            "stats": {"sha256": "bd", "lumaMean": 120.0, "thumbPixels": p1},
            "meta": {"game": _good_game_meta(preset="epic", cond="dawn", sunSimDeg=55.0, weather={"state": "Rain"})},
        }]
        dawn_findings = vc.cross_frame_findings(bad_dawn, flow.make_finding)
        self.assertEqual([f["check"] for f in dawn_findings], ["PT-LIGHTING", "PT-LIGHTING"])

        bad_dusk = [{
            "file": "/bad_dusk.png", "view": "tower", "condition": "dusk", "preset": "epic",
            "stats": {"sha256": "bk", "lumaMean": 95.0, "thumbPixels": p2},
            "meta": {"game": _good_game_meta(preset="epic", cond="dusk", sunSimDeg=None, weather={"state": "OvercastMist"})},
        }]
        dusk_findings = vc.cross_frame_findings(bad_dusk, flow.make_finding)
        self.assertEqual([f["check"] for f in dusk_findings], ["PT-LIGHTING", "PT-LIGHTING"])

        # Missing noon/night sunSimDeg, lampWeight, ev100, and rain wetness must fail closed.
        missing_night = [
            {
                "file": "/mn_noon.png", "view": "tower", "condition": "noon", "preset": "epic",
                "stats": {"sha256": "m1", "lumaMean": 150.0, "thumbPixels": p1},
                "meta": {"game": {**_good_game_meta(preset="epic", cond="noon"), "sunSimDeg": None, "ev100": None}},
            },
            {
                "file": "/mn_night.png", "view": "tower", "condition": "night", "preset": "epic",
                "stats": {"sha256": "m2", "lumaMean": 45.0, "thumbPixels": p3},
                "meta": {"game": {**_good_game_meta(preset="epic", cond="night"), "sunSimDeg": None, "lampWeight": None, "ev100": None}},
            },
            {
                "file": "/mn_rain.png", "view": "shrine", "condition": "rain", "preset": "epic",
                "stats": {"sha256": "m3", "lumaMean": 100.0, "thumbPixels": p2},
                "meta": {"game": {**_good_game_meta(preset="epic", cond="rain"), "wetness": None}},
            },
        ]
        missing_findings = vc.cross_frame_findings(missing_night, flow.make_finding)
        self.assertEqual(len(missing_findings), 5)
        self.assertTrue(all(f["check"] == "PT-LIGHTING" for f in missing_findings))

        # Auto-exposure masked DEC-161 regression: identical lumaMean (within 45) but EV100 diverged > 1.5 EV.
        ev_masked_parity = [
            {
                "file": "/ep.png", "view": "tower", "condition": "noon", "preset": "epic",
                "stats": {"sha256": "ep1", "lumaMean": 120.0, "thumbPixels": p1},
                "meta": {"game": _good_game_meta(preset="epic", cond="noon", ev100=0.0)},
            },
            {
                "file": "/lp.png", "view": "tower", "condition": "noon", "preset": "low",
                "stats": {"sha256": "lp1", "lumaMean": 118.0, "thumbPixels": p1},
                "meta": {"game": _good_game_meta(preset="low", cond="noon", ev100=-2.4)},
            },
        ]
        ev_findings = vc.cross_frame_findings(ev_masked_parity, flow.make_finding)
        self.assertEqual([f["check"] for f in ev_findings], ["PT-PRESET"])
        self.assertIn("EV100 diverged", ev_findings[0]["message"])

        # Tightened luma threshold (> 45) catches moderate luminance collapse even when EV is unchanged.
        luma_parity = [
            {
                "file": "/ep2.png", "view": "tower", "condition": "noon", "preset": "epic",
                "stats": {"sha256": "ep2", "lumaMean": 130.0, "thumbPixels": p1},
                "meta": {"game": _good_game_meta(preset="epic", cond="noon", ev100=0.0)},
            },
            {
                "file": "/lp2.png", "view": "tower", "condition": "noon", "preset": "low",
                "stats": {"sha256": "lp2", "lumaMean": 75.0, "thumbPixels": p2},
                "meta": {"game": _good_game_meta(preset="low", cond="noon", ev100=0.0)},
            },
        ]
        luma_findings = vc.cross_frame_findings(luma_parity, flow.make_finding)
        self.assertEqual([f["check"] for f in luma_findings], ["PT-PRESET"])
        self.assertIn("luminance diverged", luma_findings[0]["message"])

        # Missing EV100 in Epic/Low parity fails closed.
        missing_ev_parity = [
            {
                "file": "/ep3.png", "view": "tower", "condition": "noon", "preset": "epic",
                "stats": {"sha256": "ep3", "lumaMean": 120.0, "thumbPixels": p1},
                "meta": {"game": {**_good_game_meta(preset="epic", cond="noon"), "ev100": None}},
            },
            {
                "file": "/lp3.png", "view": "tower", "condition": "noon", "preset": "low",
                "stats": {"sha256": "lp3", "lumaMean": 120.0, "thumbPixels": p1},
                "meta": {"game": _good_game_meta(preset="low", cond="noon", ev100=0.0)},
            },
        ]
        missing_ev_findings = vc.cross_frame_findings(missing_ev_parity, flow.make_finding)
        self.assertEqual([f["check"] for f in missing_ev_findings], ["PT-PRESET"])
        self.assertIn("Missing or non-finite Epic/Low EV100", missing_ev_findings[0]["message"])


if __name__ == "__main__":
    unittest.main()
