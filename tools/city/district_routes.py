"""Generate engine-native packaged playtest scripts with stable camera, subject, weather and trace IDs."""

import json
import math

PHASES = {"day": 19800, "dusk": 33300, "night": 41400, "morning": 12600}
# The engine decodes force_weather.speed as EMurimWeatherState (1 is mist).
WEATHERS = {"clear": 0, "rain": 2, "snow": 3}
EVIDENCE_OPS = frozenset({"capture_screenshot", "follow_route"})
DETAIL_DISTANCES = (50, 100, 200, 300)
MAX_SCRIPT_JSON_BYTES = 58 * 1024
HARD_SCRIPT_JSON_CAP_BYTES = 65536
PREAMBLE_OPS = frozenset({"start_session", "ui_set_graphics_preset", "force_weather", "force_clock"})


def detail_views(studies):
    for zone, study in studies.items():
        yaw, pitch = study["yawDeg"], study["pitchDeg"]
        a, b = math.radians(yaw), math.radians(pitch)
        axis = (math.cos(b) * math.cos(a), math.cos(b) * math.sin(a), math.sin(b))
        for distance in DETAIL_DISTANCES:
            eye = [x - distance * u for x, u in zip(study["targetCm"], axis)]
            yield f"detail_{zone}_{distance}cm", eye, yaw, pitch


def _camera_spec(key, eye, yaw, pitch=-5, extra=None):
    spec = {"id": key, "eye": eye, "yaw": yaw, "pitch": pitch}
    if extra:
        for field in ("expectedSubjectId", "requiredFeatures", "maxOcclusion", "sheltered", "expectedLife"):
            if field in extra and extra[field] is not None:
                spec[field] = extra[field]
    return spec


def viewpoints(survey):
    for street in survey["coverage"]["streets"]:
        for i, sample in enumerate(street["samples"]):
            x, y, z = sample["xyz"]
            for kind, angle in (("forward", 0), ("reverse", 180), ("edge", -77 if i % 2 else 77)):
                key = sample["id"] + "_" + kind
                # Back up along the cross to include the junction in the reverse
                # frame instead of filling it with the end building's facade.
                offset = 350 if key == "LNK_D3_GuildEastCross_0_reverse" else 0
                yield key, [x, y + offset, z + 170], sample["yaw"] + angle
    for lot in survey["entities"]["lots"]:
        if lot["kind"] not in ("Modular", "Landmark"):
            continue
        x, y, z = lot["centerCm"]
        a = math.radians(lot["yawDeg"])
        dx, dy = math.sin(a), -math.cos(a)
        depth = max((px - x) * dx + (py - y) * dy for px, py in lot["worldPolyCm"])
        for name, d in (("approach", depth + 360), ("rear", -depth - 320), ("inside", depth - 135)):
            yield (
                lot["id"] + "_" + name,
                [x + d * dx, y + d * dy, z + 165],
                lot["yawDeg"] + (90 if d >= 0 else -90),
            )
    for hub in survey["entities"]["hubs"]:
        x, y, z = hub["centerCm"]
        for angle in (0, 90, 180, 270):
            yield hub["id"] + "_" + str(angle), [x, y, z + 170], angle
    for camera in survey["baselineCameras"]:
        yield camera["id"], camera["eyeCm"], camera["yawDeg"]


def _reference_lookup(survey):
    return {cam["id"]: cam for cam in survey.get("baselineCameras", []) if isinstance(cam, dict)}


def script(survey, phase, *, views=None, walks=None, preset="Epic", weather="clear", ident=None):
    if weather not in WEATHERS:
        raise ValueError(f"Unsupported weather state: {weather}")
    suffix = "" if weather == "clear" else f"-{weather}"
    ident = ident or f"District-{survey['areaId']}-{phase}{suffix}-{preset}"
    season = 3 if weather == "snow" else 0
    clock = dict(op="force_clock", year=1, season=season, day=2, tickInDay=PHASES[phase], speed=1, flag=True)
    steps = [
        dict(op="start_session"),
        dict(op="ui_set_graphics_preset", target=preset, upscaler="TSR", renderScale=100, sharpness=0.35),
        clock,
        dict(op="force_weather", weather=weather, speed=WEATHERS[weather], flag=True),
    ]
    ref_lookup = _reference_lookup(survey)

    def pose(key, p, yaw, pitch=-5):
        if key == "C03_BLD040_MundaneDoorway":
            # Use the PT-05 interaction point, then return to the locked proof pose.
            door = "BLD_D3_040_Door_01"
            steps.extend([
                dict(op="set_camera_pose", x=-960, y=-21420, z=725, yaw=0, pitch=-4, subjectId=door),
                dict(clock, flag=False),  # StepAllDoors stops when the clock is paused.
                dict(op="wait_frames", frames=8),
                dict(op="assert_ui", target="interact_prompt_visible", flag=True),
                dict(op="interact_door"),
                dict(op="wait_seconds", durationSec=0.75),
                dict(op="assert_state", target="door_fully_open", output=door, flag=True),
                dict(clock),
            ])
        steps.append(
            dict(
                op="set_camera_pose",
                x=p[0],
                y=p[1],
                z=p[2],
                yaw=(yaw + 180) % 360 - 180,
                pitch=pitch,
                subjectId=key,
            )
        )
        steps.append(dict(op="wait_frames", frames=24))

    def capture_step(key, extra=None):
        step = dict(op="capture_screenshot", output=f"{ident}-{key}.png", subjectId=key)
        meta_src = extra if extra is not None else ref_lookup.get(key)
        if isinstance(meta_src, dict):
            for field in ("expectedSubjectId", "requiredFeatures", "maxOcclusion", "sheltered", "expectedLife"):
                if meta_src.get(field) is not None:
                    step[field] = meta_src[field]
        if weather != "clear":
            step["weather"] = weather
        steps.append(step)

    for item in viewpoints(survey) if views is None else views:
        if isinstance(item, dict):
            pose(item["id"], item["eye"], item["yaw"], item.get("pitch", -5))
            capture_step(item["id"], extra=item)
        else:
            key, eye, yaw = item
            cam = ref_lookup.get(key)
            pitch = cam.get("pitchDeg", -5) if isinstance(cam, dict) else -5
            pose(key, eye, yaw, pitch)
            capture_step(key, extra=cam)
    if views is None and weather == "clear":
        for zone, study in survey.get("studies", {}).items():
            for key, eye, yaw, pitch in detail_views({zone: study}):
                pose(key, eye, yaw, pitch)
                capture_step(key, extra=study)
    for road in survey["coverage"]["streets"] if walks is None else walks:
        for rev in (False, True):
            path = road["samples"][::-1] if rev else road["samples"]
            key = road["id"] + ("_return" if rev else "_out")
            pts = [[x, y, z + 170] for x, y, z in (s["xyz"] for s in path)]
            pose(key, pts[0], path[0]["yaw"] + (180 if rev else 0))
            steps.append(
                dict(
                    op="follow_route",
                    routeId=key,
                    waypointsCm=pts,
                    stepSpeedCmPerSec=220,
                    maxFrames=min(
                        14400, 180 + math.ceil(sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) / 220 * 75)
                    ),
                    output=f"{ident}-{key}.json",
                )
            )
    steps.append(dict(op="quit_app"))
    return dict(
        schemaVersion=1,
        id=ident,
        kind="Capture",
        phase=phase,
        weather=weather,
        preset=preset,
        resolution=[2560, 1440] if preset == "Epic" else [1920, 1080],
        steps=steps,
        evidence=[s["output"] for s in steps if s["op"] in EVIDENCE_OPS],
    )


def environmental_scripts(survey, witnesses, preset="Epic"):
    """Generate matched rain/snow/night witness scripts for high-risk sites."""
    by_condition = {}
    for w in witnesses or ():
        if w.get("life"):
            by_condition.setdefault(("morning", "clear"), []).append(w)
            by_condition.setdefault(("dusk", "clear"), []).append(w)
        for cond in w.get("conditions", ()):
            if cond in WEATHERS:
                by_condition.setdefault(("day", cond), []).append(w)
            elif cond == "night":
                by_condition.setdefault(("night", "clear"), []).append(w)
    for (phase, weather), items in sorted(by_condition.items()):
        def expectations(w):
            if not w.get("life"):
                return w
            state = ("weatherResponse" if weather != "clear" else
                     {"morning": "morning", "day": "working", "dusk": "closing", "night": "closed"}[phase])
            life = {r["kind"]: r[state] for r in w["life"]}
            # Smoke can disappear at closing. Its prescribed absence needs an observation too.
            features = [f for f in w["requiredFeatures"] if f not in life]
            return dict(w, expectedLife=life, requiredFeatures=features)

        views = [
            _camera_spec(
                f"env_{w['id']}",
                w["eyeCm"],
                w["yawDeg"],
                w.get("pitchDeg", -5),
                extra=expectations(w),
            )
            for w in items
        ]
        yield script(
            survey,
            phase,
            views=views,
            walks=[],
            preset=preset,
            weather=weather,
            ident=f"District-{survey['areaId']}-env-{phase}-{weather}-{preset}",
        )


def _serialized_json_bytes(data):
    return len((json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8"))


def _split_step_groups(steps):
    preamble = []
    idx = 0
    while idx < len(steps) and steps[idx].get("op") in PREAMBLE_OPS:
        preamble.append(steps[idx])
        idx += 1
    end = len(steps)
    epilogue = []
    if end > idx and steps[end - 1].get("op") == "quit_app":
        epilogue = [steps[end - 1]]
        end -= 1
    groups = []
    current = []
    for step in steps[idx:end]:
        # Keep setup poses and assertions with the capture they prepare.
        current.append(step)
        if step["op"] in EVIDENCE_OPS:
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return preamble, groups, epilogue


def _build_chunk(template_check, chunk_id, base_id, preamble, groups, epilogue):
    prefix = base_id + "-"
    chunk_steps = [dict(s) for s in preamble]
    for grp in groups:
        for step in grp:
            copied = dict(step)
            out = copied.get("output")
            if isinstance(out, str) and out.startswith(prefix):
                copied["output"] = f"{chunk_id}-{out[len(prefix):]}"
            chunk_steps.append(copied)
    chunk_steps.extend(dict(s) for s in epilogue)
    chunk = dict(template_check)
    chunk["id"] = chunk_id
    chunk["steps"] = chunk_steps
    chunk["evidence"] = [s["output"] for s in chunk_steps if s["op"] in EVIDENCE_OPS]
    return chunk


def paginate_script(check, max_bytes=MAX_SCRIPT_JSON_BYTES):
    """Split oversized district capture scripts into deterministic <64 KiB pages."""
    if max_bytes >= HARD_SCRIPT_JSON_CAP_BYTES:
        raise ValueError(f"max_bytes ({max_bytes}) must be strictly < {HARD_SCRIPT_JSON_CAP_BYTES}")
    if _serialized_json_bytes(check) <= max_bytes:
        return [check]
    base_id = check["id"]
    preamble, groups, epilogue = _split_step_groups(check["steps"])
    if not groups:
        raise ValueError(f"Cannot paginate script {base_id} with no step groups")
    chunks = []
    current_groups = []
    part_idx = 1

    def flush(grp_list, idx_num):
        chunk_id = f"{base_id}-p{idx_num:02d}"
        built = _build_chunk(check, chunk_id, base_id, preamble, grp_list, epilogue)
        size = _serialized_json_bytes(built)
        if size >= HARD_SCRIPT_JSON_CAP_BYTES:
            raise ValueError(f"Paginated chunk {chunk_id} still exceeds 64 KiB cap ({size} bytes)")
        return built

    for grp in groups:
        candidate_groups = current_groups + [grp]
        candidate = _build_chunk(check, f"{base_id}-p{part_idx:02d}", base_id, preamble, candidate_groups, epilogue)
        if _serialized_json_bytes(candidate) <= max_bytes:
            current_groups = candidate_groups
        else:
            if not current_groups:
                raise ValueError(
                    f"Single step group in {base_id} exceeds max_bytes ({max_bytes} bytes)"
                )
            chunks.append(flush(current_groups, part_idx))
            part_idx += 1
            current_groups = [grp]
    if current_groups:
        chunks.append(flush(current_groups, part_idx))
    return chunks

