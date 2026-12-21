"""Generate engine-native packaged playtest scripts with stable camera, subject, weather and trace IDs."""

import math

PHASES = {"day": 19800, "dusk": 33300, "night": 41400}
WEATHERS = {"clear": 0, "rain": 1, "snow": 2}
DETAIL_DISTANCES = (50, 100, 200, 300)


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
        for field in ("expectedSubjectId", "requiredFeatures", "maxOcclusion", "sheltered"):
            if field in extra and extra[field] is not None:
                spec[field] = extra[field]
    return spec


def viewpoints(survey):
    for street in survey["coverage"]["streets"]:
        for i, sample in enumerate(street["samples"]):
            x, y, z = sample["xyz"]
            for kind, angle in (("forward", 0), ("reverse", 180), ("edge", -77 if i % 2 else 77)):
                yield sample["id"] + "_" + kind, [x, y, z + 170], sample["yaw"] + angle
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
    steps = [
        dict(op="start_session"),
        dict(op="ui_set_graphics_preset", target=preset, upscaler="TSR", renderScale=100, sharpness=0.35),
        dict(op="force_weather", weather=weather, speed=0, flag=True),
        dict(op="force_clock", year=1, season=season, day=2, tickInDay=PHASES[phase], speed=1, flag=True),
    ]
    ref_lookup = _reference_lookup(survey)

    def pose(key, p, yaw, pitch=-5):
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
            for field in ("expectedSubjectId", "requiredFeatures", "maxOcclusion", "sheltered"):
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
        for key, eye, yaw, pitch in detail_views(survey.get("studies", {})):
            pose(key, eye, yaw, pitch)
            capture_step(key)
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
        evidence=[s["output"] for s in steps if "output" in s],
    )


def environmental_scripts(survey, witnesses, preset="Epic"):
    """Generate matched rain/snow/night witness scripts for high-risk sites."""
    by_condition = {}
    for w in witnesses or ():
        for cond in w.get("conditions", ()):
            if cond in ("rain", "snow"):
                by_condition.setdefault(("day", cond), []).append(w)
            elif cond == "night":
                by_condition.setdefault(("night", "clear"), []).append(w)
    for (phase, weather), items in sorted(by_condition.items()):
        views = [
            _camera_spec(
                f"env_{w['id']}",
                w["eyeCm"],
                w["yawDeg"],
                w.get("pitchDeg", -5),
                extra=w,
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

