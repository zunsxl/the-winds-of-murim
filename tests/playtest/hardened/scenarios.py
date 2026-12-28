"""Deterministic and real-time JSON scenario builders (< 64 KiB) for hardened playtests."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

MAX_SCRIPT_BYTES = 65000
REPO_ROOT = Path(__file__).resolve().parents[3]

TICKS_PER_HOUR = 1800
CLEAR, MIST, RAIN, SNOW = range(4)
SPRING, SUMMER, AUTUMN, WINTER = range(4)

DEFAULT_HERO_CONFIG: Dict[str, object] = {
    "startFeetCm": [-17700.0, -3400.0, 200.0],
    "startYawDeg": -26.0,
    "walkSpeedCmPerSec": 140.0,
    "jogSpeedCmPerSec": 380.0,
    "sprintSpeedCmPerSec": 590.0,
    "doorReachCm": 350.0,
}
DEFAULT_CAMERA_CONFIG: Dict[str, object] = {
    "mouseDegPerCount": 0.14,
}

# Verified collision-free ST-06 street route & D1-01_Door_01 coordinates on L_ShuangjinCrossings
# (scouted from Content/Data/HeroMovement.json, traversal.py, and city layout).
HERO_START_XY_CM: Tuple[float, float] = (-17700.0, -3400.0)
HERO_START_YAW_DEG: float = -26.0
ST06_CORNER_P1_CM: Tuple[float, float] = (-16500.0, -1600.0)
ST06_DOOR_TURN_P2_CM: Tuple[float, float] = (-15765.0, -1638.7)
ST06_EAST_END_CM: Tuple[float, float] = (-12700.0, -1800.0)

ST06_LEG1_BEARING_DEG: float = 56.310
ST06_EAST_BEARING_DEG: float = -3.013
ST06_WEST_BEARING_DEG: float = 176.987

# Black-Market Den courtyard gate directly north of P2 on ST-06 (clearOpeningCm=300, 0 obstructions).
HERO_DOOR_ID: str = "D1-01_Door_01"
HERO_DOOR_WORLD_CM: Tuple[float, float, float] = (-15765.0, -2370.3, 251.3)

SWEEP_CONDITIONS: Dict[str, Tuple[float, int, int, int]] = {
    "dawn": (7.25, SPRING, 3, CLEAR),
    "noon": (12.0, SPRING, 3, CLEAR),
    "dusk": (18.0, AUTUMN, 3, CLEAR),
    "rain": (18.5, SPRING, 3, RAIN),
    "mist": (9.0, AUTUMN, 3, MIST),
    "night": (22.5, SPRING, 3, CLEAR),
    "snow": (12.0, WINTER, 3, SNOW),
}


@dataclass(frozen=True)
class CaptureWaypoint:
    """One scripted deterministic camera waypoint in L_ShuangjinCrossings."""

    name: str
    district: str
    condition: str
    pose: Tuple[float, float, float, float, float]  # x, y, z, yaw, pitch (UE cm / deg)
    door_poses: Tuple[Tuple[float, float, float, float, float], ...] = ()
    door_ids: Tuple[str, ...] = ()

    @property
    def filename(self) -> str:
        return f"HP-{self.name}__{self.condition}.png"


HALL_DOOR_POSES: Tuple[Tuple[float, float, float, float, float], ...] = (
    (7916.0, -1540.0, 1220.0, 0.0, 0.0),
    (7916.0, -1660.0, 1220.0, 0.0, 0.0),
)
HALL_DOOR_IDS: Tuple[str, ...] = ("D4-02_Door_01", "D4-02_Door_02")

# 15 verified deterministic capture sweep waypoints from tools/shuangjin/engine/views.py,
# covering all 6 Shuangjin districts (D1-D6), overview, 2 interiors, open-door hall view,
# and 5 time/weather conditions (grouped by condition to minimize settle overhead).
DEFAULT_SWEEP_WAYPOINTS: Tuple[CaptureWaypoint, ...] = (
    # Noon (11)
    CaptureWaypoint("wharf-yard", "D1", "noon", (-16500.0, -3900.0, 360.0, -24.444, 3.316)),
    CaptureWaypoint("market-lane", "D2", "noon", (-5800.0, 3100.0, 560.0, 119.358, -0.624)),
    CaptureWaypoint("inspection-yard", "D3", "noon", (-7900.0, -17600.0, 960.0, -38.928, 2.399)),
    CaptureWaypoint("SJ-02-0-out", "D4", "noon", (-1500.0, 9200.0, 800.0, -56.31, 1.509)),
    CaptureWaypoint("SJ-03-centre", "D4", "noon", (6600.0, -1600.0, 1160.0, 123.565, 2.803)),
    CaptureWaypoint(
        "SJ-04-open-court",
        "D4",
        "noon",
        (7250.0, -1600.0, 1160.0, 0.0, 0.917),
        door_poses=HALL_DOOR_POSES,
        door_ids=HALL_DOOR_IDS,
    ),
    CaptureWaypoint("SJ-04-hall", "D4", "noon", (8300.0, -1600.0, 1250.0, -16.699, -2.742)),
    CaptureWaypoint("teahouse-interior", "D4", "noon", (6900.0, -7400.0, 1285.0, -97.595, 2.082)),
    CaptureWaypoint("well-court", "D5", "noon", (12630.0, -11670.0, 2560.0, -39.92, 1.196)),
    CaptureWaypoint("shrine", "D6", "noon", (-6500.0, 18100.0, 2160.0, -144.462, 4.652)),
    CaptureWaypoint("overview-north", "Overview", "noon", (-19500.0, -23500.0, 9660.0, 47.984, -16.868)),
    # Dawn (1)
    CaptureWaypoint("SJ-01-crown", "D2", "dawn", (-5636.6, 6990.2, 960.0, 71.565, -3.276)),
    # Dusk (1)
    CaptureWaypoint("SJ-05-street", "D4", "dusk", (7600.0, 650.0, 1230.0, -160.56, -2.224)),
    # Rain (1)
    CaptureWaypoint("SJ-01-arch", "D2", "rain", (-3500.0, 6300.0, 195.0, 161.645, 4.185)),
    # Night (1)
    CaptureWaypoint("tower", "D6", "night", (-5500.0, 18350.0, 2160.0, 148.815, 22.94)),
)


def load_hero_configs(repo_root: Path = REPO_ROOT) -> Tuple[Dict[str, object], Dict[str, object]]:
    """Load HeroMovement.json and HeroCamera.json with safe compiled fallbacks."""
    hero = dict(DEFAULT_HERO_CONFIG)
    cam = dict(DEFAULT_CAMERA_CONFIG)
    move_path = repo_root / "Content" / "Data" / "HeroMovement.json"
    cam_path = repo_root / "Content" / "Data" / "HeroCamera.json"
    if move_path.is_file():
        try:
            loaded = json.loads(move_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                hero.update(loaded)
        except (OSError, json.JSONDecodeError):
            pass
    if cam_path.is_file():
        try:
            loaded = json.loads(cam_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                cam.update(loaded)
        except (OSError, json.JSONDecodeError):
            pass
    return hero, cam


def serialize_script_compact(script_data: Dict[str, object]) -> str:
    """Serialize playtest script JSON compactly and enforce the UE5 64 KiB loader cap."""
    text = json.dumps(script_data, separators=(",", ":"))
    size = len(text.encode("utf-8"))
    if size > MAX_SCRIPT_BYTES:
        raise ValueError(f"Playtest script '{script_data.get('id')}' is {size} bytes (> {MAX_SCRIPT_BYTES} cap)")
    return text + "\n"


def _clock_step(condition: str, *, paused: bool = False) -> Dict[str, object]:
    hour, season, day, _ = SWEEP_CONDITIONS[condition]
    return {
        "op": "force_clock",
        "year": 1,
        "season": season,
        "day": day,
        "tickInDay": round(hour * TICKS_PER_HOUR),
        "speed": 1,
        "flag": paused,
    }


def _weather_step(condition: str) -> Dict[str, object]:
    _, _, _, weather = SWEEP_CONDITIONS[condition]
    return {"op": "force_weather", "speed": weather, "flag": True}


class _HeroScriptTrack:
    """FPS-independent wall-clock builder for Hua Yan on-foot playtest scripts."""

    def __init__(self, hero: Dict[str, object], camera: Dict[str, object]) -> None:
        start = hero.get("startFeetCm", [HERO_START_XY_CM[0], HERO_START_XY_CM[1], 200.0])
        self.start_x = float(start[0]) if isinstance(start, list) and len(start) >= 2 else HERO_START_XY_CM[0]
        self.start_y = float(start[1]) if isinstance(start, list) and len(start) >= 2 else HERO_START_XY_CM[1]
        self.start_yaw = float(hero.get("startYawDeg", HERO_START_YAW_DEG))
        self.x = self.start_x
        self.y = self.start_y
        self.yaw = self.start_yaw
        self.deg_per_count = float(camera.get("mouseDegPerCount", 0.14))
        self.speeds = {
            "walk": float(hero.get("walkSpeedCmPerSec", 140.0)),
            "jog": float(hero.get("jogSpeedCmPerSec", 380.0)),
            "sprint": float(hero.get("sprintSpeedCmPerSec", 590.0)),
        }
        self.steps: List[Dict[str, object]] = []

    def add(self, op: str, **fields: object) -> None:
        self.steps.append({"op": op, **fields})

    def turn_to_yaw(self, target_yaw: float, pitch_deg: float = 0.0) -> None:
        delta = math.remainder(target_yaw - self.yaw, 360.0)
        counts_x = round(delta / self.deg_per_count, 3)
        counts_y = round(pitch_deg / self.deg_per_count, 3)
        self.add("inject_look", x=counts_x, y=counts_y)
        self.yaw = target_yaw

    def move_gait(self, gait: str, duration_sec: float) -> None:
        gait_flags = {"walk": {"alt": True}, "jog": {}, "sprint": {"flag": True}}[gait]
        self.add("inject_key", forward=1, **gait_flags)
        self.add("wait_seconds", durationSec=round(duration_sec, 3))
        dist = self.speeds[gait] * duration_sec
        self.x += dist * math.cos(math.radians(self.yaw))
        self.y += dist * math.sin(math.radians(self.yaw))

    def stop(self, settle_sec: float = 0.35) -> None:
        self.add("inject_key", forward=0, right=0)
        if settle_sec > 0.0:
            self.add("wait_seconds", durationSec=round(settle_sec, 3))

    def reset_to_start(self, settle_sec: float = 0.35) -> None:
        """Reset hero pose & camera cleanly to startFeetCm/startYawDeg via return_home (zero drift)."""
        self.stop(0.15)
        self.add("return_home")
        if settle_sec > 0.0:
            self.add("wait_seconds", durationSec=round(settle_sec, 3))
        self.x = self.start_x
        self.y = self.start_y
        self.yaw = self.start_yaw


def _append_modal_roundtrip_steps(track: _HeroScriptTrack) -> None:
    """Exercise HUD toggle, Pass Time modal, and Pause -> Settings -> Resume without soft-locks."""
    track.add("toggle_hud")
    track.add("assert_state", target="hud_hidden", flag=True)
    track.add("wait_seconds", durationSec=0.2)
    track.add("toggle_hud")
    track.add("assert_state", target="hud_hidden", flag=False)

    track.add("open_pass_time")
    track.add("assert_session_state", target="PassTimeModal")
    track.add("wait_seconds", durationSec=0.2)
    track.add("close_pass_time")
    track.add("assert_session_state", target="LiveCity")

    track.add("open_pause_menu")
    track.add("assert_session_state", target="PauseMenu")
    track.add("wait_seconds", durationSec=0.25)
    track.add("open_settings_modal")
    track.add("assert_session_state", target="SettingsModal")
    track.add("wait_seconds", durationSec=0.25)
    track.add("close_settings_modal")
    track.add("assert_session_state", target="PauseMenu")
    track.add("close_pause_menu")
    track.add("assert_session_state", target="LiveCity")


def build_critical_path_script(
    *,
    run_index: int = 1,
    preset: str = "High",
    resolution: Tuple[int, int] = (1920, 1080),
    hero_config: Optional[Dict[str, object]] = None,
    camera_config: Optional[Dict[str, object]] = None,
    door_id: str = HERO_DOOR_ID,
    warmup_sec: float = 1.5,
) -> Dict[str, object]:
    """Build a ~25-35s real-time v0.3.0 core critical path playtest script (< 64 KiB)."""
    if hero_config is None or camera_config is None:
        loaded_hero, loaded_cam = load_hero_configs()
        hero_config = hero_config or loaded_hero
        camera_config = camera_config or loaded_cam

    check_id = f"HP-CRIT-{run_index:02d}"
    telemetry_file = f"{check_id}-telemetry.json"
    material_audit_file = f"{check_id}-materials.json"

    track = _HeroScriptTrack(hero_config, camera_config)
    track.add("ui_set_graphics_preset", target=preset, upscaler="TSR", renderScale=100.0, sharpness=0.35)
    track.add("show_layer", target="engine_messages", flag=False)
    track.add("wait_ready")
    track.add("assert_session_state", target="TitleScreen")

    track.add("start_session")
    track.add("assert_session_state", target="LiveCity")
    track.add("set_play_mode", target="hero")
    track.add("force_weather", speed=CLEAR, flag=True)
    track.add("force_clock", year=1, season=SPRING, day=3, tickInDay=round(12.0 * TICKS_PER_HOUR), speed=1, flag=False)
    track.add("wait_ready")
    track.add("wait_seconds", durationSec=round(max(0.5, warmup_sec), 3))

    track.add("reset_soak_baseline")
    track.add("perf_window_begin", target="critical_path")
    track.add("assert_hero", requireGrounded=True, speed=0, minValue=0.0, output="checkpoint")

    # Leg 1 & 2: Start -> P1 (-16500, -1600) -> P2 (-15765, -1638.7) on ST-06.
    track.turn_to_yaw(ST06_LEG1_BEARING_DEG)
    track.move_gait("walk", 2.5)
    track.move_gait("jog", 4.75)
    track.stop(0.25)
    track.turn_to_yaw(ST06_EAST_BEARING_DEG)
    track.move_gait("jog", 1.98)
    track.stop(0.25)

    # Leg 3: Approach Black-Market Den gate D1-01_Door_01, toggle open & closed, return to P2.
    track.turn_to_yaw(-90.0)
    track.move_gait("jog", 1.3)
    track.stop(0.3)
    track.add("interact_door")
    track.add("wait_seconds", durationSec=1.0)
    track.add("assert_state", target="door_fully_open", output=door_id, flag=True)
    track.add("interact_door")
    track.add("wait_seconds", durationSec=1.0)
    track.add("assert_state", target="door_fully_open", output=door_id, flag=False)
    track.turn_to_yaw(90.0)
    track.move_gait("jog", 1.3)
    track.stop(0.25)

    # Leg 4: Sprint + Jump + Shoulder Swap along ST-06 East.
    track.turn_to_yaw(ST06_EAST_BEARING_DEG)
    track.move_gait("sprint", 2.0)
    track.add("hero_jump")
    track.add("wait_seconds", durationSec=0.8)
    track.add("hero_shoulder_swap")
    track.move_gait("sprint", 1.0)
    track.stop(0.35)
    track.add("hero_shoulder_swap")
    track.add("assert_hero", requireGrounded=True, speed=0, minValue=1500.0)

    _append_modal_roundtrip_steps(track)

    # Resume jog briefly after modals to confirm zero input freeze or soft-lock.
    track.add("assert_hero", requireGrounded=True, speed=0, minValue=0.0, output="checkpoint")
    track.move_gait("jog", 1.1)
    track.stop(0.35)
    track.add("assert_hero", requireGrounded=True, speed=0, minValue=200.0)

    track.add("perf_window_end")
    track.add("audit_materials", flag=True, output=material_audit_file)
    track.add("sample_telemetry", target=check_id, output=telemetry_file)
    track.add("return_to_title")
    track.add("assert_session_state", target="TitleScreen")
    track.add("wait_seconds", durationSec=0.25)
    track.add("quit_app")

    script_data: Dict[str, object] = {
        "schemaVersion": 1,
        "id": check_id,
        "kind": "Measure",
        "deterministic": False,
        "enforceEpicPreset": False,
        "resolution": [int(resolution[0]), int(resolution[1])],
        "evidence": [telemetry_file, material_audit_file],
        "steps": track.steps,
    }
    serialize_script_compact(script_data)
    return script_data


def _append_soak_lap(track: _HeroScriptTrack, remaining_sec: float, lap: int) -> float:
    """Append one drift-proof ST-06 patrol lap (~34s) and return simulated wall seconds added."""
    weather_cycle = (CLEAR, MIST, RAIN, CLEAR)
    spent = 0.0
    if lap > 0:
        track.reset_to_start(0.35)
        track.add("assert_hero", requireGrounded=True, speed=0, minValue=0.0, output="checkpoint")
        spent += 0.5

    legs = (
        (ST06_LEG1_BEARING_DEG, "jog", 5.65, 0.25, False),
        (ST06_EAST_BEARING_DEG, "jog", 7.0, 0.3, False),
        (ST06_WEST_BEARING_DEG, "jog", 6.8, 0.3, False),
        (ST06_EAST_BEARING_DEG, "sprint", 3.6, 0.35, True),
        (ST06_WEST_BEARING_DEG, "jog", 6.5, 0.3, False),
    )
    for yaw_deg, gait, dur, stop_sec, do_jump_swap in legs:
        rem = remaining_sec - spent
        if rem <= 0.2:
            return spent
        move_dur = min(dur, rem)
        track.turn_to_yaw(yaw_deg)
        track.move_gait(gait, move_dur)
        spent += move_dur
        if do_jump_swap and (remaining_sec - spent) > 1.2:
            track.add("hero_jump")
            track.add("wait_seconds", durationSec=0.8)
            track.add("hero_shoulder_swap")
            spent += 0.8
        track.stop(stop_sec)
        spent += stop_sec

    track.add("assert_hero", requireGrounded=True, speed=0, minValue=500.0)
    track.add("force_weather", speed=weather_cycle[(lap + 1) % len(weather_cycle)], flag=True)
    return spent


def build_soak_script(
    *,
    duration_sec: int = 300,
    preset: str = "High",
    resolution: Tuple[int, int] = (1920, 1080),
    warmup_sec: float = 15.0,
    hero_config: Optional[Dict[str, object]] = None,
    camera_config: Optional[Dict[str, object]] = None,
) -> Dict[str, object]:
    """Build a drift-proof 5-minute continuous patrol soak script on ST-06 (< 64 KiB)."""
    if hero_config is None or camera_config is None:
        loaded_hero, loaded_cam = load_hero_configs()
        hero_config = hero_config or loaded_hero
        camera_config = camera_config or loaded_cam

    check_id = "HP-SOAK"
    telemetry_file = f"{check_id}-telemetry.json"
    material_audit_file = f"{check_id}-materials.json"

    track = _HeroScriptTrack(hero_config, camera_config)
    track.add("ui_set_graphics_preset", target=preset, upscaler="TSR", renderScale=100.0, sharpness=0.35)
    track.add("show_layer", target="engine_messages", flag=False)
    track.add("wait_ready")
    track.add("start_session")
    track.add("set_play_mode", target="hero")
    track.add("force_weather", speed=CLEAR, flag=True)
    track.add("force_clock", year=1, season=SPRING, day=3, tickInDay=round(12.0 * TICKS_PER_HOUR), speed=1, flag=False)
    track.add("wait_ready")

    # Warmup: prime streaming cells, locomotion states, and Mist/Rain VFX pools with 1 full patrol
    # lap before snapping to start and recording the steady-state memory/perf soak baseline.
    track.add("wait_seconds", durationSec=round(max(2.0, min(5.0, float(warmup_sec))), 2))
    track.add("force_weather", speed=MIST, flag=True)
    track.add("wait_seconds", durationSec=1.0)
    track.add("force_weather", speed=RAIN, flag=True)
    track.add("wait_seconds", durationSec=1.5)
    track.add("force_weather", speed=CLEAR, flag=True)
    _append_soak_lap(track, 34.0, 0)
    track.add("force_weather", speed=CLEAR, flag=True)
    track.reset_to_start(0.5)
    track.add("wait_ready")
    track.add("reset_soak_baseline")
    track.add("perf_window_begin", target="soak_5min")
    track.add("assert_hero", requireGrounded=True, speed=0, minValue=0.0, output="checkpoint")

    elapsed = 0.0
    lap = 0
    while elapsed < float(duration_sec):
        rem = float(duration_sec) - elapsed
        if lap > 0 and rem < 7.0:
            track.add("wait_seconds", durationSec=round(rem, 2))
            break
        elapsed += _append_soak_lap(track, rem, lap)
        lap += 1

    track.stop(0.35)
    track.add("assert_hero", requireGrounded=True, speed=0, minValue=100.0)
    track.add("perf_window_end")
    track.add("audit_materials", flag=True, output=material_audit_file)
    track.add("sample_telemetry", target=check_id, output=telemetry_file)
    track.add("quit_app")

    script_data: Dict[str, object] = {
        "schemaVersion": 1,
        "id": check_id,
        "kind": "Measure",
        "deterministic": False,
        "enforceEpicPreset": False,
        "resolution": [int(resolution[0]), int(resolution[1])],
        "evidence": [telemetry_file, material_audit_file],
        "steps": track.steps,
    }
    serialize_script_compact(script_data)
    return script_data


def _door_toggle_steps(
    poses: Sequence[Tuple[float, float, float, float, float]],
    door_ids: Sequence[str],
    opened: bool,
) -> List[Dict[str, object]]:
    steps: List[Dict[str, object]] = []
    for x, y, z, yaw, pitch in poses:
        steps.append({"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch})
        steps.append({"op": "interact_door"})
        steps.append({"op": "wait_seconds", "durationSec": 0.9})
    for door_id in door_ids:
        steps.append({"op": "assert_state", "target": "door_fully_open", "output": door_id, "flag": opened})
    return steps


def build_capture_sweep_script(
    *,
    waypoints: Sequence[CaptureWaypoint] = DEFAULT_SWEEP_WAYPOINTS,
    preset: str = "High",
    resolution: Tuple[int, int] = (1920, 1080),
    first_settle_frames: int = 75,
    settle_frames: int = 36,
) -> Dict[str, object]:
    """Build a deterministic 1080p capture sweep script across scripted Shuangjin waypoints (< 64 KiB)."""
    if not waypoints:
        raise ValueError("capture sweep requires at least one waypoint")

    check_id = "HP-SWEEP"
    telemetry_file = f"{check_id}-telemetry.json"
    material_audit_file = f"{check_id}-materials.json"

    steps: List[Dict[str, object]] = [
        {"op": "start_session"},
        {"op": "ui_set_graphics_preset", "target": preset, "upscaler": "TSR", "renderScale": 100.0, "sharpness": 0.35},
        {"op": "toggle_hud"},
        {"op": "show_layer", "target": "engine_messages", "flag": False},
        {"op": "wait_frames", "frames": 30},
        {"op": "wait_ready"},
    ]

    active_condition: Optional[str] = None
    evidence: List[str] = []

    for idx, wp in enumerate(waypoints):
        if wp.condition != active_condition:
            steps.append(_clock_step(wp.condition, paused=False))
            steps.append(_weather_step(wp.condition))
            active_condition = wp.condition

        if wp.door_poses:
            steps.extend(_door_toggle_steps(wp.door_poses, wp.door_ids, True))

        x, y, z, yaw, pitch = wp.pose
        frames = first_settle_frames if idx == 0 else settle_frames
        steps.append({"op": "set_camera_pose", "x": x, "y": y, "z": z, "yaw": yaw, "pitch": pitch})
        steps.append({"op": "wait_frames", "frames": frames})
        steps.append({"op": "wait_ready"})
        steps.append(_clock_step(wp.condition, paused=True))
        steps.append({"op": "wait_frames", "frames": 8})
        steps.append({"op": "audit_materials", "flag": True})
        steps.append({"op": "capture_screenshot", "output": wp.filename})
        steps.append(_clock_step(wp.condition, paused=False))
        evidence.append(wp.filename)

        if wp.door_poses:
            steps.extend(_door_toggle_steps(wp.door_poses, wp.door_ids, False))

    steps.append({"op": "audit_materials", "flag": True, "output": material_audit_file})
    steps.append({"op": "sample_telemetry", "target": check_id, "output": telemetry_file})
    steps.append({"op": "quit_app"})
    evidence.extend([material_audit_file, telemetry_file])

    script_data: Dict[str, object] = {
        "schemaVersion": 1,
        "id": check_id,
        "kind": "Capture",
        "deterministic": True,
        "enforceEpicPreset": False,
        "resolution": [int(resolution[0]), int(resolution[1])],
        "evidence": evidence,
        "steps": steps,
    }
    serialize_script_compact(script_data)
    return script_data
