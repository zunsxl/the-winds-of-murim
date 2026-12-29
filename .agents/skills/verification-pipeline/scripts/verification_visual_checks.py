#!/usr/bin/env python3
"""Deterministic visual, exposure, shader, sidecar, and cross-frame invariants for nightly playtests.

Separated from verification_playtest.py so image analysis and sidecar verification stay pure, fast,
and thoroughly testable without Unreal launches.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any

GATE = "playtest"
ENGINE = "tools/shuangjin/engine"
HOOK_CPP = "Source/MurimGame/Private/Automation/MurimPlaytestHookSubsystem.cpp"
HERO_CAMERA_CPP = "Source/MurimGame/Private/Hero/MurimHeroCameraComponent.cpp"
ATMOSPHERE_JSON = "Content/Data/Crossings/Atmosphere.json"

PRESETS: dict[str, tuple[str, int, int]] = {"epic": ("Epic", 2560, 1440), "low": ("Low", 1920, 1080)}
SCALABILITY_LEVELS: dict[str, int] = {"epic": 3, "low": 0}
OCCLUSION_KEYS: tuple[str, ...] = (
    "r.DistanceFieldAO",
    "r.AOQuality",
    "r.AmbientOcclusionLevels",
    "r.Lumen.DiffuseIndirect.Allow",
    "r.AOSpecularOcclusionMode",
    "r.Shadow.Virtual.ResolutionLodBiasLocal",
    "r.LightMaxDrawDistanceScale",
)
OCCLUSION_EXPECTED: dict[str, tuple[int | float, ...]] = {
    "Low": (1, 1, 1, 0, 0, 0.0, 0.7),
    "Epic": (1, 2, -1, 1, 1, 0.0, 0.82),
}

THUMB_SIZE = (160, 90)
MIN_LUMA_MEAN = 2.0
MIN_LUMA_STDDEV = 1.5
MIN_LUMA_P95 = 8.0
MAX_LUMA_MEAN = 250.0
MAX_WHITEOUT_RATIO = 0.70
WHITEOUT_CHANNEL_MIN = 252
MAX_MAGENTA_RATIO = 0.005
EV100_MIN, EV100_MAX = -6.0, 18.0
MAX_WANTING_TEXTURES = 50
MIN_CONDITION_RGB_DIFF = 2.0
MAX_PRESET_LUMA_DELTA = 45.0
MAX_PRESET_EV_DELTA = 1.5
MIN_NIGHT_EV_DROP = 0.5


def _make_finding(
    make_finding_fn: Any,
    check: str,
    severity: str,
    location: str,
    message: str,
    fix: str,
    evidence: list[str] | None = None,
) -> dict[str, Any]:
    made: dict[str, Any] = make_finding_fn(GATE, check, severity, location, message, fix)
    return {**made, "evidence": evidence} if evidence else made


def _is_finite_number(value: Any) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def wrong_occlusion_settings(actual: dict[str, Any], preset_label: str) -> list[str]:
    """Return every city occlusion CVar that disagrees with the expected preset configuration."""
    expected_tuple = OCCLUSION_EXPECTED.get(preset_label)
    if expected_tuple is None:
        return []
    problems: list[str] = []
    for key, expected in zip(OCCLUSION_KEYS, expected_tuple):
        value = actual.get(key)
        if type(expected) is float:
            ok = type(value) in (int, float) and abs(value - expected) <= 1e-4
        else:
            ok = type(value) is int and value == expected
        if not ok:
            problems.append(f"{preset_label} {key}={expected} (got {value!r})")
    return problems


def _luma_percentile(hist: list[int], pct: float) -> float:
    total = sum(hist)
    if total <= 0:
        return 0.0
    cutoff = math.ceil(pct * total)
    running = 0
    for level, count in enumerate(hist):
        running += count
        if running >= cutoff:
            return float(level)
    return 255.0


def analyze_image(path: Path) -> dict[str, Any]:
    """Compute compact visual diagnostics and a downsampled RGB buffer for one PNG capture."""
    from PIL import Image, ImageStat

    raw_bytes = path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    with Image.open(path) as image:
        width, height = image.size
        rgb = image.convert("RGB")
        grey = rgb.convert("L")
        stats = ImageStat.Stat(grey)
        luma_mean = float(stats.mean[0])
        luma_stddev = float(stats.stddev[0])
        luma_p95 = _luma_percentile(grey.histogram(), 0.95)
        thumb = rgb.resize(THUMB_SIZE, Image.BILINEAR)
        pixel_getter = getattr(thumb, "get_flattened_data", thumb.getdata)
        pixels = list(pixel_getter())

    total = max(1, len(pixels))
    whiteout_count = 0
    magenta_count = 0
    for red, green, blue in pixels:
        if red >= WHITEOUT_CHANNEL_MIN and green >= WHITEOUT_CHANNEL_MIN and blue >= WHITEOUT_CHANNEL_MIN:
            whiteout_count += 1
        elif red >= 220 and green <= 35 and blue >= 220:
            magenta_count += 1

    return {
        "sha256": sha256,
        "width": width,
        "height": height,
        "lumaMean": luma_mean,
        "lumaStddev": luma_stddev,
        "lumaP95": luma_p95,
        "whiteoutRatio": whiteout_count / total,
        "magentaRatio": magenta_count / total,
        "thumbPixels": pixels,
    }


def evaluate_image_findings(
    path: Path,
    name: str,
    make_finding_fn: Any,
    *,
    stats: dict[str, Any] | None = None,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Detect unreadable, black/crushed, flat, whiteout, or missing-magenta-shader captures."""
    try:
        info = stats if stats is not None else analyze_image(path)
    except OSError:
        return None, [
            _make_finding(
                make_finding_fn,
                "PT-PICTURE",
                "HIGH",
                "",
                f"The picture {name} cannot be read.",
                "Take it again and verify PNG encoding.",
                [str(path)],
            )
        ]

    findings: list[dict[str, Any]] = []
    mean, stddev, p95 = info["lumaMean"], info["lumaStddev"], info["lumaP95"]
    if mean < MIN_LUMA_MEAN or p95 < MIN_LUMA_P95:
        findings.append(
            _make_finding(
                make_finding_fn,
                "PT-BLACK",
                "HIGH",
                "",
                f"The game shows a black or crushed-dark frame for {name} (mean={mean:.1f}, p95={p95:.1f}).",
                "Check that the lights, exposure, camera and materials of this place load.",
                [str(path)],
            )
        )
    elif stddev < MIN_LUMA_STDDEV:
        findings.append(
            _make_finding(
                make_finding_fn,
                "PT-BLACK",
                "HIGH",
                "",
                f"The game shows one flat colour instead of {name} (mean={mean:.1f}, stddev={stddev:.2f}).",
                "Check that the scene rendered onto the offscreen viewport instead of a blank buffer.",
                [str(path)],
            )
        )

    whiteout = info["whiteoutRatio"]
    if mean > MAX_LUMA_MEAN or whiteout > MAX_WHITEOUT_RATIO:
        findings.append(
            _make_finding(
                make_finding_fn,
                "PT-EXPOSURE",
                "HIGH",
                ATMOSPHERE_JSON,
                f"Blown-out whiteout exposure in {name} (mean={mean:.1f}, whiteout={whiteout * 100:.1f}%).",
                "Check auto-exposure, sky/sun intensity, and fog scattering for this condition.",
                [str(path)],
            )
        )

    magenta = info["magentaRatio"]
    if magenta >= MAX_MAGENTA_RATIO:
        findings.append(
            _make_finding(
                make_finding_fn,
                "PT-SHADER",
                "HIGH",
                "",
                f"Hot-magenta missing/error shader pixels visible in {name} ({magenta * 100:.2f}% of frame).",
                "Locate the material or shader failing to compile in this view and repair it.",
                [str(path)],
            )
        )
    return info, findings


def unwrap_game_meta(meta: Any) -> dict[str, Any]:
    """Return the inner game sidecar dictionary whether reading a promoted .json or raw .meta.json."""
    if not isinstance(meta, dict):
        return {}
    inner = meta.get("game")
    return inner if isinstance(inner, dict) else meta


def _check_capture_identity(
    game: dict[str, Any],
    *,
    name: str,
    file: str,
    preset: str,
    expected_run_id: str | None,
    make_finding_fn: Any,
) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if expected_run_id and game.get("runId") != expected_run_id:
        found.append(
            _make_finding(
                make_finding_fn,
                "PT-CAPTURE",
                "HIGH",
                HOOK_CPP,
                f"Stale or wrong-run capture metadata for {name}: expected runId {expected_run_id}, got {game.get('runId')!r}.",
                "Ensure old captures are cleared and every frame carries the active -PlaytestRunId.",
                [file],
            )
        )
    method = game.get("captureMethod")
    if method != "offscreenViewport":
        found.append(
            _make_finding(
                make_finding_fn,
                "PT-CAPTURE",
                "HIGH",
                HOOK_CPP,
                f"Capture {name} reported captureMethod={method!r} instead of 'offscreenViewport'.",
                "Fix offscreen viewport sizing and sidecar writing so captures come from the real swapchain viewport.",
                [file],
            )
        )
    _, width, height = PRESETS[preset]
    obs_w, obs_h = game.get("observedBackbufferWidth"), game.get("observedBackbufferHeight")
    if type(obs_w) is not int or type(obs_h) is not int or obs_w != width or obs_h != height:
        found.append(
            _make_finding(
                make_finding_fn,
                "PT-CAPTURE",
                "HIGH",
                HOOK_CPP,
                f"Capture {name} rendered at {obs_w}x{obs_h} instead of native {preset} {width}x{height}.",
                "Ensure -ResX/-ResY/-ForceRes and preset resolution settle before capture.",
                [file],
            )
        )
    return found


def _check_preset_and_render(
    game: dict[str, Any],
    *,
    name: str,
    file: str,
    preset: str,
    check_occlusion: bool,
    make_finding_fn: Any,
) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    label = PRESETS[preset][0]
    level = SCALABILITY_LEVELS[preset]
    preset_issues: list[str] = []
    if game.get("effectivePreset") != label:
        preset_issues.append(f"effectivePreset={game.get('effectivePreset')!r} (expected {label!r})")
    if type(game.get("scalabilityLevel")) is not int or game.get("scalabilityLevel") != level:
        preset_issues.append(f"scalabilityLevel={game.get('scalabilityLevel')!r} (expected {level})")
    render_scale = game.get("renderScalePct")
    if not _is_finite_number(render_scale) or abs(float(render_scale) - 100.0) > 1e-3:
        preset_issues.append(f"renderScalePct={render_scale!r} (expected 100)")
    if game.get("activeUpscalerRenderer") != "TSR":
        preset_issues.append(f"activeUpscalerRenderer={game.get('activeUpscalerRenderer')!r} (expected 'TSR')")
    if check_occlusion:
        occlusion = game.get("occlusion")
        if not isinstance(occlusion, dict):
            preset_issues.append(f"missing occlusion CVar block (got {occlusion!r})")
        else:
            preset_issues.extend(wrong_occlusion_settings(occlusion, label))
    if preset_issues:
        found.append(
            _make_finding(
                make_finding_fn,
                "PT-PRESET",
                "HIGH",
                "Config/DefaultScalability.ini",
                f"Graphics preset drift in {name}: {'; '.join(preset_issues[:4])}.",
                "Restore the expected preset scalability, upscaler, and city occlusion CVar settings.",
                [file],
            )
        )
    return found


def check_sidecar_integrity(
    meta: Any,
    *,
    name: str,
    file: str,
    preset: str,
    make_finding_fn: Any,
    expected_run_id: str | None = None,
    check_occlusion: bool = True,
    check_lens: bool = True,
    check_exposure: bool = True,
) -> list[dict[str, Any]]:
    """Verify capture provenance, viewport method, preset CVars, lens clearance, EV100, and streaming health."""
    game = unwrap_game_meta(meta)
    if not game:
        return [
            _make_finding(
                make_finding_fn,
                "PT-META",
                "HIGH",
                HOOK_CPP,
                f"Missing or unreadable capture metadata sidecar for {name}.",
                "Ensure the playtest hook writes valid UTF-8 .meta.json beside every PNG capture.",
                [file],
            )
        ]

    found = _check_capture_identity(
        game, name=name, file=file, preset=preset, expected_run_id=expected_run_id, make_finding_fn=make_finding_fn
    )
    found += _check_preset_and_render(
        game, name=name, file=file, preset=preset, check_occlusion=check_occlusion, make_finding_fn=make_finding_fn
    )
    if check_lens:
        lens_blocked = game.get("lensBlocked")
        if lens_blocked is True:
            found.append(
                _make_finding(
                    make_finding_fn,
                    "PT-CAMERA",
                    "HIGH",
                    HERO_CAMERA_CPP,
                    f"Camera lens is obstructed in {name} (nearPlaneHitDistanceCm={game.get('nearPlaneHitDistanceCm')!r}).",
                    "Clear the obstacle or repair the camera sweep at this pose.",
                    [file],
                )
            )
        elif lens_blocked is not False:
            found.append(
                _make_finding(
                    make_finding_fn,
                    "PT-META",
                    "HIGH",
                    HOOK_CPP,
                    f"Missing or non-boolean lensBlocked telemetry in {name} (got {lens_blocked!r}).",
                    "Ensure viewport lens occlusion readings are emitted in every live capture sidecar.",
                    [file],
                )
            )
    if check_exposure:
        ev100 = game.get("ev100")
        if not _is_finite_number(ev100) or not EV100_MIN <= float(ev100) <= EV100_MAX:
            found.append(
                _make_finding(
                    make_finding_fn,
                    "PT-EXPOSURE",
                    "HIGH",
                    ATMOSPHERE_JSON,
                    f"Missing or out-of-range auto-exposure EV100 in {name}: {ev100!r}.",
                    "Check post-process exposure bounds, eye adaptation readiness, and lighting intensities.",
                    [file],
                )
            )
    if game.get("naniteAsyncBusy") is True:
        found.append(
            _make_finding(
                make_finding_fn,
                "PT-STREAMING",
                "MEDIUM",
                HOOK_CPP,
                f"Nanite async streaming was still active when {name} was captured.",
                "Ensure wait_ready waits for Nanite streaming updates before capture.",
                [file],
            )
        )
    wanting = game.get("wantingTextures")
    if type(wanting) is int and wanting > MAX_WANTING_TEXTURES:
        found.append(
            _make_finding(
                make_finding_fn,
                "PT-STREAMING",
                "MEDIUM",
                HOOK_CPP,
                f"{wanting} textures were still wanting higher mips when {name} was captured.",
                "Flush texture streaming in wait_ready or reduce streaming pool pressure.",
                [file],
            )
        )
    return found


def _mean_rgb_diff(pixels_a: list[tuple[int, int, int]], pixels_b: list[tuple[int, int, int]]) -> float:
    if not pixels_a or len(pixels_a) != len(pixels_b):
        return 0.0
    total = 0
    for (ra, ga, ba), (rb, gb, bb) in zip(pixels_a, pixels_b):
        total += abs(ra - rb) + abs(ga - gb) + abs(ba - bb)
    return total / (3.0 * len(pixels_a))


def _check_sun_and_lamp(
    cond: str, label: str, file: str, sun_deg: Any, lamp: Any, weather_state: Any, make_finding_fn: Any
) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if cond == "night":
        if not _is_finite_number(sun_deg) or float(sun_deg) >= 0.0:
            found.append(_make_finding(
                make_finding_fn, "PT-LIGHTING", "HIGH", ATMOSPHERE_JSON,
                f"Night capture {label} has invalid or above-horizon sun elevation (sunSimDeg={sun_deg!r}).",
                "Check night clock hour and sun elevation schedule.", [file],
            ))
        if not _is_finite_number(lamp) or float(lamp) < 0.5:
            found.append(_make_finding(
                make_finding_fn, "PT-LIGHTING", "HIGH", ATMOSPHERE_JSON,
                f"Night capture {label} did not bring urban lamps up (lampWeight={lamp!r}).",
                "Check urban lamp schedule in MurimTimeWeatherSubsystem and Atmosphere.json.", [file],
            ))
    elif cond == "noon":
        if not _is_finite_number(sun_deg) or float(sun_deg) < 20.0:
            found.append(_make_finding(
                make_finding_fn, "PT-LIGHTING", "HIGH", ATMOSPHERE_JSON,
                f"Noon capture {label} has missing or low sun elevation (sunSimDeg={sun_deg!r}).",
                "Check noon clock hour and sun elevation curve.", [file],
            ))
    elif cond in ("dawn", "dusk"):
        low_deg, high_deg = (0.0, 35.0) if cond == "dawn" else (-10.0, 30.0)
        if weather_state != "Clear":
            found.append(_make_finding(
                make_finding_fn, "PT-LIGHTING", "HIGH", ATMOSPHERE_JSON,
                f"{cond.capitalize()} capture {label} rendered weather state {weather_state!r} instead of 'Clear'.",
                f"Verify forced clear {cond} weather settlement before capture.", [file],
            ))
        if not _is_finite_number(sun_deg) or not low_deg <= float(sun_deg) <= high_deg:
            found.append(_make_finding(
                make_finding_fn, "PT-LIGHTING", "HIGH", ATMOSPHERE_JSON,
                f"{cond.capitalize()} capture {label} has out-of-range sun elevation (sunSimDeg={sun_deg!r}, expected {low_deg:g}..{high_deg:g}).",
                f"Check {cond} clock hour and sun elevation curve.", [file],
            ))
    return found


def _check_condition_sidecar(
    entry: dict[str, Any], make_finding_fn: Any
) -> list[dict[str, Any]]:
    game = unwrap_game_meta(entry.get("meta"))
    if not game:
        return []
    cond = str(entry.get("condition", "")).partition("-")[0]
    label = f"{entry.get('preset', 'epic')}:{entry.get('view')}__{entry.get('condition')}"
    file = str(entry.get("file", ""))
    weather = game.get("weather") if isinstance(game.get("weather"), dict) else {}
    weather_state = weather.get("state")
    found = _check_sun_and_lamp(cond, label, file, game.get("sunSimDeg"), game.get("lampWeight"), weather_state, make_finding_fn)

    if cond == "rain":
        if weather_state != "Rain":
            found.append(_make_finding(
                make_finding_fn, "PT-LIGHTING", "HIGH", ATMOSPHERE_JSON,
                f"Rain capture {label} rendered weather state {weather_state!r} instead of 'Rain'.",
                "Verify forced weather state settlement before capture.", [file],
            ))
        wetness = game.get("wetness")
        if not _is_finite_number(wetness) or float(wetness) <= 0.05:
            found.append(_make_finding(
                make_finding_fn, "PT-LIGHTING", "HIGH", ATMOSPHERE_JSON,
                f"Rain capture {label} stayed dry or missing wetness telemetry (wetness={wetness!r}).",
                "Verify rain wetness accumulation and MPC binding.", [file],
            ))
    elif cond == "snow" and weather_state != "Snow":
        found.append(_make_finding(
            make_finding_fn, "PT-LIGHTING", "HIGH", ATMOSPHERE_JSON,
            f"Snow capture {label} rendered weather state {weather_state!r} instead of 'Snow'.",
            "Verify forced snow weather settlement before capture.", [file],
        ))
    elif cond == "mist" and weather_state != "OvercastMist":
        found.append(_make_finding(
            make_finding_fn, "PT-LIGHTING", "HIGH", ATMOSPHERE_JSON,
            f"Mist capture {label} rendered weather state {weather_state!r} instead of 'OvercastMist'.",
            "Verify forced mist weather settlement before capture.", [file],
        ))
    return found


def _check_duplicate_hashes(entries: list[dict[str, Any]], make_finding_fn: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    seen_by_group: dict[str, dict[str, str]] = {}
    for entry in entries:
        stats = entry.get("stats")
        if not isinstance(stats, dict) or not stats.get("sha256"):
            continue
        is_walk = entry.get("condition") == "walk"
        group = "walk" if is_walk else f"stills:{entry.get('preset', 'epic')}"
        label = str(entry.get("view")) if is_walk else f"{entry.get('view')}__{entry.get('condition')}"
        sha = str(stats["sha256"])
        bucket = seen_by_group.setdefault(group, {})
        if sha in bucket and bucket[sha] != label:
            found.append(
                _make_finding(
                    make_finding_fn,
                    "PT-FROZEN",
                    "HIGH",
                    HOOK_CPP,
                    f"Duplicate identical framebuffer detected between {bucket[sha]} and {label} in {group}.",
                    "Investigate frozen swapchain capture, skipped camera cut, or stale PNG reuse.",
                    [str(entry.get("file", ""))],
                )
            )
        else:
            bucket[sha] = label
    return found


def _check_noon_night_ev(
    preset: str, view: str, noon_entry: dict[str, Any], night_entry: dict[str, Any], make_finding_fn: Any
) -> list[dict[str, Any]]:
    noon_game = unwrap_game_meta(noon_entry.get("meta"))
    night_game = unwrap_game_meta(night_entry.get("meta"))
    ev_noon, ev_night = noon_game.get("ev100"), night_game.get("ev100")
    evidence = [str(noon_entry.get("file", "")), str(night_entry.get("file", ""))]
    if not (_is_finite_number(ev_noon) and _is_finite_number(ev_night)):
        return [
            _make_finding(
                make_finding_fn,
                "PT-LIGHTING",
                "HIGH",
                ATMOSPHERE_JSON,
                f"Missing or non-finite noon/night EV100 comparison on {preset}:{view} (noon={ev_noon!r}, night={ev_night!r}).",
                "Ensure viewport auto-exposure ev100 is emitted for both noon and night captures.",
                evidence,
            )
        ]
    sheltered = bool(noon_game.get("sheltered") or night_game.get("sheltered"))
    if sheltered:
        if abs(float(ev_night) - float(ev_noon)) < MIN_NIGHT_EV_DROP:
            return [
                _make_finding(
                    make_finding_fn,
                    "PT-LIGHTING",
                    "HIGH",
                    ATMOSPHERE_JSON,
                    f"Interior night EV100 ({ev_night:.2f}) barely shifted from noon ({ev_noon:.2f}) on {preset}:{view}.",
                    "Verify interior night lamps and auto-exposure adaptation.",
                    evidence,
                )
            ]
        return []
    if float(ev_night) >= float(ev_noon) - MIN_NIGHT_EV_DROP:
        return [
            _make_finding(
                make_finding_fn,
                "PT-LIGHTING",
                "HIGH",
                ATMOSPHERE_JSON,
                f"Night EV100 ({ev_night:.2f}) did not drop below noon ({ev_noon:.2f}) on {preset}:{view}.",
                "Verify night sky, sun shutdown, and auto-exposure adaptation.",
                evidence,
            )
        ]
    return []


def _check_cross_condition_divergence(stills: list[dict[str, Any]], make_finding_fn: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    by_view: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for entry in stills:
        by_view.setdefault((str(entry.get("preset", "epic")), str(entry.get("view"))), []).append(entry)

    for (preset, view), group in by_view.items():
        if len(group) < 2:
            continue
        by_cond = {str(e.get("condition")): e for e in group}
        items = list(by_cond.items())
        for idx, (cond_a, entry_a) in enumerate(items):
            stats_a = entry_a.get("stats")
            if not isinstance(stats_a, dict) or not stats_a.get("thumbPixels"):
                continue
            for cond_b, entry_b in items[idx + 1 :]:
                stats_b = entry_b.get("stats")
                if not isinstance(stats_b, dict) or not stats_b.get("thumbPixels"):
                    continue
                diff = _mean_rgb_diff(stats_a["thumbPixels"], stats_b["thumbPixels"])
                if diff < MIN_CONDITION_RGB_DIFF:
                    found.append(
                        _make_finding(
                            make_finding_fn,
                            "PT-LIGHTING",
                            "HIGH",
                            ATMOSPHERE_JSON,
                            f"Lighting/weather did not change on {preset}:{view} between {cond_a} and {cond_b} (RGB diff={diff:.2f}).",
                            "Verify time-of-day clock, forced weather, and lighting overrides take effect.",
                            [str(entry_a.get("file", "")), str(entry_b.get("file", ""))],
                        )
                    )
        if "noon" in by_cond and "night" in by_cond:
            found += _check_noon_night_ev(preset, view, by_cond["noon"], by_cond["night"], make_finding_fn)
    return found


def _check_preset_parity(stills: list[dict[str, Any]], make_finding_fn: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    by_shot: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    for entry in stills:
        by_shot.setdefault((str(entry.get("view")), str(entry.get("condition"))), {})[str(entry.get("preset", "epic"))] = entry

    for (view, cond), presets in by_shot.items():
        if "epic" not in presets or "low" not in presets:
            continue
        epic_stats = presets["epic"].get("stats")
        low_stats = presets["low"].get("stats")
        if isinstance(epic_stats, dict) and isinstance(low_stats, dict):
            delta = abs(float(low_stats["lumaMean"]) - float(epic_stats["lumaMean"]))
            if delta > MAX_PRESET_LUMA_DELTA:
                found.append(
                    _make_finding(
                        make_finding_fn,
                        "PT-PRESET",
                        "HIGH",
                        "Config/DefaultScalability.ini",
                        f"Low preset luminance diverged severely from Epic on {view}__{cond} "
                        f"(Low={low_stats['lumaMean']:.1f}, Epic={epic_stats['lumaMean']:.1f}, delta={delta:.1f}).",
                        "Inspect Low-preset sky occlusion, Nanite pool, and post-process overrides (DEC-161).",
                        [str(presets["low"].get("file", "")), str(presets["epic"].get("file", ""))],
                    )
                )
        epic_game = unwrap_game_meta(presets["epic"].get("meta"))
        low_game = unwrap_game_meta(presets["low"].get("meta"))
        ev_epic, ev_low = epic_game.get("ev100"), low_game.get("ev100")
        if epic_game or low_game:
            if not (_is_finite_number(ev_epic) and _is_finite_number(ev_low)):
                found.append(
                    _make_finding(
                        make_finding_fn,
                        "PT-PRESET",
                        "HIGH",
                        "Config/DefaultScalability.ini",
                        f"Missing or non-finite Epic/Low EV100 comparison on {view}__{cond} "
                        f"(Low={ev_low!r}, Epic={ev_epic!r}).",
                        "Ensure viewport auto-exposure ev100 is emitted on both Epic and Low captures (DEC-161).",
                        [str(presets["low"].get("file", "")), str(presets["epic"].get("file", ""))],
                    )
                )
            else:
                ev_delta = abs(float(ev_low) - float(ev_epic))
                if ev_delta > MAX_PRESET_EV_DELTA:
                    found.append(
                        _make_finding(
                            make_finding_fn,
                            "PT-PRESET",
                            "HIGH",
                            "Config/DefaultScalability.ini",
                            f"Low preset auto-exposure EV100 diverged from Epic on {view}__{cond} "
                            f"(Low={ev_low:.2f}, Epic={ev_epic:.2f}, delta={ev_delta:.2f} EV).",
                            "Inspect Low-preset sky occlusion, DFAO, and lighting overrides masked by eye adaptation (DEC-161).",
                            [str(presets["low"].get("file", "")), str(presets["epic"].get("file", ""))],
                        )
                    )
    return found


def cross_frame_findings(entries: list[dict[str, Any]], make_finding_fn: Any) -> list[dict[str, Any]]:
    """Run duplicate-framebuffer, per-condition physical lighting, cross-condition, and Epic/Low parity checks."""
    found = _check_duplicate_hashes(entries, make_finding_fn)
    stills = [entry for entry in entries if entry.get("condition") != "walk"]
    for entry in stills:
        found += _check_condition_sidecar(entry, make_finding_fn)
    found += _check_cross_condition_divergence(stills, make_finding_fn)
    found += _check_preset_parity(stills, make_finding_fn)
    return found
