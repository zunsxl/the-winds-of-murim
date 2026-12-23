"""Plan, capture and verify one district or representative street slice. All evidence stays outside cooked Content."""

import argparse
from graphlib import TopologicalSorter
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools/city"), str(ROOT / "tools/dcc")]
import city_coverage as coverage
import district_routes as routes
import district_capture
import district_design
import district_viewer
import shuangjin_common as sj
from shuangjin_street_levels import WEST_RIBBONS
import shuangjin_v3_geom as geom

WEIGHTS = dict(
    composition=15,
    density=10,
    architecture=10,
    story=15,
    microdetail=15,
    weathering=15,
    materials=5,
    light=5,
    terrain=5,
    physical=5,
)
WAVES = ("foundation", "architecture", "craft", "microdetail", "weathering", "integration", "acceptance")
CLASSES = {"developed", "underdeveloped", "empty", "open", "transition", "natural", "defective", "protected"}
SCOPE_MODES = ("street", "district")
WORST = {"streets": 5, "architecture": 5, "interior": 1, "repetition": 1, "transition": 1, "openSpace": 1}
CORE_BRIEF_FIELDS = (
    "identity",
    "materials",
    "density",
    "circulation",
    "workflows",
    "lighting",
    "references",
    "reject",
)
DESIGNER_BRIEF_FIELDS = (
    "positiveReferences",
    "unacceptableExamples",
    "cleanAndEmptyRules",
    "visibilityCriteria",
)
BASE_HISTORY_FIELDS = ("age", "means", "occupant", "occupation", "maintenance", "repair")
FULL_BRIEF_FIELDS = BASE_HISTORY_FIELDS + (
    "originalUse",
    "interruptedTask",
    "materialExposure",
    "cleanVsDirt",
    "asymmetry",
    "recognition",
    "constraints",
    "rejectionCriteria",
)
FINDING_STATUSES = ("open", "assigned", "corrected_awaiting_verification", "independently_verified")
DISPOSITION_ACTIONS = ("resolve_in_release", "defer_with_owner_approval", "not_applicable")
PT29_PRESETS = ("Low", "Medium", "High", "Epic", "Cinematic")
EXCEPTIONS_FILE = ROOT / "docs/reviews/district-exceptions.json"
STREET_BUFFER_CM = 2200.0


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def load_exceptions(root=ROOT, region="Shuangjin", area=None):
    """Load the cross-release exception, carried-forward finding, and street-receipt registry."""
    path = Path(root) / "docs/reviews/district-exceptions.json"
    if not path.is_file():
        return {"schemaVersion": 1, "decisions": [], "findings": [], "streetReceipts": []}
    data = load(path)
    decisions = [
        d
        for d in data.get("decisions", [])
        if (not region or d.get("region") == region) and (not area or d.get("area") == area)
    ]
    findings = [
        f
        for f in data.get("findings", [])
        if (not region or f.get("region") == region) and (not area or f.get("area") == area)
    ]
    receipts = [
        r
        for r in data.get("streetReceipts", [])
        if (not region or r.get("region", "Shuangjin") == region) and (not area or r.get("area") == area)
    ]
    return {
        "schemaVersion": data.get("schemaVersion", 1),
        "decisions": decisions,
        "findings": findings,
        "streetReceipts": receipts,
    }


def open_exception_ids(registry, area):
    """Return open cross-release exception and finding IDs applicable to an area."""
    if not registry:
        return {}
    items = {}
    for dec in registry.get("decisions", []):
        if dec.get("status", "open") == "open" and (not area or dec.get("area") == area):
            items[dec["id"]] = dec
    for finding in registry.get("findings", []):
        if finding.get("status", "open") != "independently_verified" and (
            not area or finding.get("area") == area
        ):
            items[finding["id"]] = finding
    return items


def record_release_exception(registry_path, entry):
    """Persist a released_by_exception record; waived releases can never auto-promote as benchmarks."""
    required_keys = ("id", "release", "region", "area", "owner", "reason", "affectedLocations", "nextReviewMilestone")
    for k in required_keys:
        require(entry.get(k), f"Missing exception field {k}")
    data = load(registry_path) if registry_path.is_file() else {
        "schemaVersion": 1,
        "decisions": [],
        "findings": [],
        "streetReceipts": [],
    }
    record_item = dict(
        entry,
        decisionType="released_by_exception",
        verdict="FAIL",
        benchmarkEligible=False,
        status=entry.get("status", "open"),
    )
    existing = [d for d in data.get("decisions", []) if d.get("id") != record_item["id"]]
    existing.append(record_item)
    data["decisions"] = existing
    save(registry_path, data)
    return record_item


def audit(area, root=ROOT):
    """Rebuild the denominator from the candidate, without local skill dependencies."""
    require(re.fullmatch("D[1-6]", area), "Choose one Shuangjin district D1..D6")
    rec = next(
        d
        for d in load(root / "Content/Data/ShuangjinDistricts.json")["districts"]
        if d["id"].split("_")[0] == area
    )
    geo = geom.TerrainGeography(root / "ArtSource/Terrain/Shuangjin.vars.json")
    layout = sj.load_layout(root)
    data = coverage.for_district(layout, rec)
    voids = coverage.dry_flags(rec, data, geo)
    gaps = coverage.corridor_gaps(data["Lots"], data["Links"])[1]
    if area == "D3":
        # Sample the same turns as the exported paving. The feeder graph
        # alone cuts through BLD_D3_013 and BLD_D3_019.
        data["Links"] = [
            dict(link, pointsCm=[list(p) for p in WEST_RIBBONS[link["id"]]])
            if link["id"] in WEST_RIBBONS else link
            for link in data["Links"]
        ]
    rows = sj.read_table(root / f"Staging/City/Placement_{area}.json")
    analysis = coverage.analyze(rec, data, voids, gaps, rows, geo)
    lots = [
        dict(r, worldPolyCm=geom.world_footprint_corners(r["centerCm"], r["yawDeg"], r["footprintCm"]))
        for r in data["Lots"]
    ]
    hubs = [r for r in data["Links"] if r["kind"] == "hub"]
    return dict(areaId=area, coverage=analysis, entities=dict(lots=lots, hubs=hubs), baselineCameras=[])


def lot_digest(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _near_street_points(point_xy, street_points, radius_cm=STREET_BUFFER_CM):
    if not street_points:
        return True
    return any(math.dist(point_xy, sp[:2]) <= radius_cm for sp in street_points)


def _select_street_slice(survey, street_ids):
    cov = survey["coverage"]
    by_id = {r["id"]: r for r in cov["streets"]}
    require(street_ids and all(s in by_id for s in street_ids), "Invalid --streets selection for area")
    pts = [s["xyz"] for sid in street_ids for s in by_id[sid].get("samples", [])]
    lot_map = {r["id"]: r for r in survey["entities"].get("lots", [])}
    active_lots = []
    for b in cov["buildings"]:
        lot = lot_map.get(b["id"])
        center = lot["centerCm"][:2] if lot and "centerCm" in lot else b.get("centerCm", [0, 0])[:2]
        if not pts or _near_street_points(center, pts):
            active_lots.append(b["id"])
    active_cells = []
    for cell in cov["cells"]:
        xy = cell.get("xy") or cell.get("xyCm") or cell.get("centerCm")
        if not pts or not xy or _near_street_points(xy[:2], pts):
            active_cells.append(cell["id"])
    require(all(by_id[k].get("samples") for k in street_ids), "Street needs walk samples")
    require(active_lots and active_cells, "Choose a street with buildings and land cells")
    return list(street_ids), active_lots, active_cells


def template(survey, scope_mode="district", street_ids=None):
    require(scope_mode in SCOPE_MODES, f"Unknown scopeMode {scope_mode}")
    cov = survey["coverage"]
    brief_keys = CORE_BRIEF_FIELDS + DESIGNER_BRIEF_FIELDS
    plan = dict(
        schemaVersion=3,
        design="",
        area=survey["areaId"],
        scopeMode=scope_mode,
        integrationLead="",
        brief=dict.fromkeys(brief_keys, ""),
        zones={},
        histories={},
        studies={},
        routes={r["id"]: "" for r in cov["streets"]},
        land={r["id"]: "" for r in cov["cells"]},
        protection={r["id"]: "" for r in cov["buildings"]},
        original={
            r["id"]: lot_digest(r) for r in survey["entities"]["lots"] if r["kind"] in ("Landmark", "Modular")
        },
        exceptions={},
        exceptionDispositions={},
        environmentalWitnesses=[],
        changedExclusions={},
        tickets={w: [] for w in WAVES},
        referenceViews=[],
    )
    if scope_mode == "street":
        selected_streets, active_lots, active_cells = _select_street_slice(survey, street_ids)
        active_lot_set = set(active_lots)
        active_street_set = set(selected_streets)
        active_cell_set = set(active_cells)
        plan["streetSlice"] = dict(
            streetIds=selected_streets,
            lotIds=active_lots,
            cellIds=active_cells,
            singleOwner="",
            mundaneInteriorLotId="",
            transitionNote="",
        )
        for sid in plan["routes"]:
            if sid not in active_street_set:
                plan["routes"][sid] = "out_of_scope"
        for cid in plan["land"]:
            if cid not in active_cell_set:
                plan["land"][cid] = "out_of_scope"
        for bid in plan["protection"]:
            if bid in active_lot_set:
                plan["histories"][bid] = dict.fromkeys(FULL_BRIEF_FIELDS, "")
            else:
                plan["protection"][bid] = "out_of_scope"
    else:
        plan["histories"] = {r["id"]: dict.fromkeys(FULL_BRIEF_FIELDS, "") for r in cov["buildings"]}
    return plan


def active_survey(plan, survey):
    """Filter survey down to active street-slice entities when scopeMode == 'street'."""
    if plan.get("scopeMode", "district") != "street":
        return survey
    sl = plan.get("streetSlice") or {}
    street_set = set(sl.get("streetIds") or [])
    lot_set = set(sl.get("lotIds") or []) | (set(plan["protection"]) - set(plan["original"]))
    cell_set = set(sl.get("cellIds") or [])
    cov = survey["coverage"]
    active_street_objs = [r for r in cov["streets"] if r["id"] in street_set]
    street_pts = [s["xyz"] for r in active_street_objs for s in r.get("samples", [])]
    filtered_cov = dict(
        cov,
        streets=active_street_objs,
        buildings=[r for r in cov["buildings"] if r["id"] in lot_set],
        cells=[r for r in cov["cells"] if r["id"] in cell_set],
        gaps=[g for g in cov["gaps"] if not g.get("linkId") or g["linkId"] in street_set],
    )
    filtered_hubs = [
        h
        for h in survey["entities"].get("hubs", [])
        if not street_pts or _near_street_points(h["centerCm"][:2], street_pts)
    ]
    filtered_entities = dict(
        survey["entities"],
        lots=[l for l in survey["entities"].get("lots", []) if l["id"] in lot_set],
        hubs=filtered_hubs,
    )
    return dict(survey, coverage=filtered_cov, entities=filtered_entities)


def _check_reference_views(views):
    require(bool(views), "Need reference views")
    require(len({v["id"] for v in views}) == len(views), "Duplicate reference view")
    for v in views:
        require(
            re.fullmatch(r"[A-Za-z0-9_-]+", v["id"])
            and len(v["eyeCm"]) == 3
            and all(math.isfinite(n) for n in [*v["eyeCm"], v["yawDeg"]]),
            "Bad reference pose",
        )
        if "expectedSubjectId" in v:
            require(
                isinstance(v["expectedSubjectId"], str) and v["expectedSubjectId"].strip(),
                "Invalid expectedSubjectId on " + v["id"],
            )
        if "requiredFeatures" in v:
            feats = v["requiredFeatures"]
            require(
                isinstance(feats, list) and feats and all(isinstance(f, str) and f.strip() for f in feats),
                "Invalid requiredFeatures on " + v["id"],
            )
        if "maxOcclusion" in v:
            occ = v["maxOcclusion"]
            require(isinstance(occ, (int, float)) and 0.0 <= float(occ) <= 1.0, "Invalid maxOcclusion on " + v["id"])


def _check_environmental_witnesses(witnesses):
    seen = set()
    for w in witnesses or ():
        wid = w.get("id", "")
        require(re.fullmatch(r"[A-Za-z0-9_-]+", wid) and wid not in seen, "Bad environmental witness id " + wid)
        seen.add(wid)
        require(
            len(w.get("eyeCm", [])) == 3
            and all(math.isfinite(n) for n in [*w["eyeCm"], w["yawDeg"], w.get("pitchDeg", -5)]),
            "Bad environmental witness pose " + wid,
        )
        conds = w.get("conditions") or []
        require(
            isinstance(conds, list) and conds and set(conds) <= {"clear", "rain", "snow", "night"},
            "Bad environmental witness conditions " + wid,
        )
        require(isinstance(w.get("sheltered"), bool), "Missing sheltered boolean on witness " + wid)


def check_plan(plan, survey, technical=False, exceptions_registry=None):
    scope_mode = plan.get("scopeMode", "district")
    require(scope_mode in SCOPE_MODES, "Unknown scopeMode " + str(scope_mode))
    schema_v = plan.get("schemaVersion", 1)
    require(schema_v == 3, "Production requires schema 3. Regenerate the template and settle the design.")
    cov = survey["coverage"]
    require(plan["area"] == survey["areaId"], "Wrong district")

    expected_brief = set(CORE_BRIEF_FIELDS + DESIGNER_BRIEF_FIELDS)
    require(expected_brief <= set(plan.get("brief", {})), "Missing brief coverage")
    require(
        all(isinstance(plan["brief"][k], str) and plan["brief"][k].strip() for k in expected_brief),
        "Incomplete design brief",
    )

    street_ids_all = {r["id"] for r in cov["streets"]}
    cell_ids_all = {r["id"] for r in cov["cells"]}
    bldg_ids_all = {r["id"] for r in cov["buildings"]}
    require(street_ids_all <= set(plan["routes"]), "Missing routes coverage")
    require(cell_ids_all <= set(plan["land"]), "Missing land coverage")
    require(bldg_ids_all <= set(plan["protection"]), "Missing protection coverage")

    additions = set(plan["protection"]) - set(plan["original"])
    require(all(plan["protection"][k] == "open" for k in additions), "New lots must be open")
    if scope_mode == "street":
        sl = plan.get("streetSlice") or {}
        active_streets = set(sl.get("streetIds") or [])
        active_lots = set(sl.get("lotIds") or [])
        active_cells = set(sl.get("cellIds") or [])
        require(active_streets and active_streets <= street_ids_all, "Street slice needs valid streetIds")
        _, measured_lots, measured_cells = _select_street_slice(survey, active_streets)
        require(active_lots and active_lots == set(measured_lots) - additions,
                "Street slice must include the complete surveyed lot selection")
        require(active_cells and active_cells == set(measured_cells),
                "Street slice must include the complete surveyed cell selection")
        require(
            isinstance(sl.get("singleOwner"), str) and sl["singleOwner"].strip(),
            "Street slice requires a named singleOwner",
        )
        require(
            isinstance(sl.get("transitionNote"), str) and sl["transitionNote"].strip(),
            "Street slice requires a difficult transition note",
        )
        mundane = sl.get("mundaneInteriorLotId")
        require(mundane in active_lots and plan["protection"][mundane] in ("open", "conditional")
                and any(l["id"] == mundane and l["kind"] == "Modular" for l in survey["entities"]["lots"]),
                "Street slice requires an active ordinary modular interior")
        active_lots |= additions
        require(1 <= len(plan["zones"]) <= 3, "Street slice needs one to three zones")
        for sid, val in plan["routes"].items():
            if sid not in active_streets:
                require(val == "out_of_scope", "Out-of-slice street must be out_of_scope: " + sid)
        for cid, val in plan["land"].items():
            if cid in active_cells:
                require(val in CLASSES, "Unclassified active land " + cid)
            else:
                require(val == "out_of_scope", "Out-of-slice cell must be out_of_scope: " + cid)
        for bid, val in plan["protection"].items():
            if bid in active_lots:
                require(val in ("hard", "conditional", "open"), "Unknown protection " + bid)
            else:
                require(val == "out_of_scope", "Out-of-slice lot must be out_of_scope: " + bid)
        active_route_zones = {plan["routes"][sid] for sid in active_streets}
        require(
            active_route_zones == set(plan["zones"]),
            "Each active street needs a zone and each zone an active street",
        )
    else:
        active_lots = bldg_ids_all | additions
        require(all(c in CLASSES for c in plan["land"].values()), "Unclassified land")
        require(
            all(c in ("hard", "conditional", "open") for c in plan["protection"].values()),
            "Unknown protection",
        )
        require(2 <= len(plan["zones"]) <= 5, "Need two to five zones")
        require(
            set(plan["routes"].values()) == set(plan["zones"]),
            "Each route needs a zone and each zone a route",
        )
        lead = plan.get("integrationLead")
        require(isinstance(lead, str) and lead.strip(), "District plan requires named integrationLead")

    expected_original = {
        r["id"]: lot_digest(r) for r in survey["entities"]["lots"] if r["kind"] in ("Landmark", "Modular")
    }
    changed_lots = set()
    for key, digest in plan["original"].items():
        mode = plan["protection"][key]
        if expected_original.get(key) != digest:
            changed_lots.add(key)
            require(mode not in ("hard", "out_of_scope"), "Protected lot changed " + key)
            require(mode == "open" or plan["exceptions"].get(key), "Missing approved exception " + key)

    _check_reference_views(plan.get("referenceViews", []))
    _check_environmental_witnesses(plan.get("environmentalWitnesses", []))
    check_proof_plan(plan)

    for key in active_lots:
        hist = plan.get("histories", {}).get(key)
        require(isinstance(hist, dict), "Missing building history " + key)
        mode = plan["protection"].get(key, "open")
        needs_full = (
            scope_mode == "street" or mode in ("open", "conditional") or key in changed_lots
        )
        req_fields = FULL_BRIEF_FIELDS if needs_full else BASE_HISTORY_FIELDS
        require(
            all(str(hist.get(f) or "").strip() for f in req_fields),
            f"Incomplete building {'brief' if needs_full else 'history'} " + key,
        )

    require(set(plan["studies"]) == set(plan["zones"]), "One detail study per zone required")
    for key, study in plan["studies"].items():
        require(
            re.fullmatch(r"[A-Za-z0-9_-]+", key)
            and len(study["targetCm"]) == 3
            and all(math.isfinite(x) for x in [*study["targetCm"], study["yawDeg"], study["pitchDeg"]])
            and -89 <= study["pitchDeg"] <= 89,
            "Invalid detail camera " + key,
        )
        require(
            all(
                isinstance(study.get(k), str) and study[k].strip()
                for k in ("activity", "contactWear", "accumulation", "asymmetry", "districtExposure")
            ),
            "Incomplete wear study " + key,
        )
    for zone in plan["zones"].values():
        require(
            all(zone.get(k) for k in ("owner", "intendedUse", "tradeStory", "density", "anchors")),
            "Incomplete zone",
        )

    if exceptions_registry is not None:
        open_items = open_exception_ids(exceptions_registry, plan["area"])
        disps = plan.get("exceptionDispositions") or {}
        for item_id in open_items:
            disp = disps.get(item_id)
            require(
                isinstance(disp, dict)
                and disp.get("action") in DISPOSITION_ACTIONS
                and str(disp.get("owner") or "").strip()
                and str(disp.get("rationale") or "").strip(),
                "Missing disposition for carried-forward exception/finding " + item_id,
            )

    if technical:
        if scope_mode == "street":
            require(len(plan["tickets"]["craft"]) == 1, "Street needs a single craft deliverable")
        tickets = [ticket for wave in WAVES for ticket in plan["tickets"][wave]]
        require(
            all(plan["tickets"][w] for w in WAVES)
            and len(set(tickets)) == len(tickets)
            and all(re.fullmatch(r"ARCH-\d+", t) for t in tickets),
            "Seven disjoint wave assignments required",
        )


def check_wave_dependencies(plan, plan_path, *, require_graph=False):
    """Schema 2 maps the approved outcomes to stages, independent of worker assignments."""
    if not plan_path.name.endswith("-district.json"):
        require(not require_graph, "Expected versioned district filename")
        return
    version = plan_path.name.removesuffix("-district.json")
    path = plan_path.with_name(version + "-dag.json")
    if not path.exists():
        require(not require_graph, "Missing scheduling graph for rolling district")
        return  # Older standalone district plans have no scheduling artifact.
    dag = load(path)
    if dag.get("schemaVersion") == 1:
        require(not require_graph, "Expected schema 2 graph")
        return
    require(dag.get("schemaVersion") == 2 and dag.get("version") == version, "Wrong district graph")
    graph = {t["id"]: set(t["dependsOn"]) for t in dag["tickets"]}
    stages = {key: i for i, wave in enumerate(WAVES) for key in plan["tickets"][wave]}
    require(len(graph) == len(dag["tickets"]) and graph.keys() == stages.keys(),
            "District waves must cover every deliverable exactly once")
    require(all(deps <= graph.keys() for deps in graph.values()), "Unknown district prerequisite")
    ancestors = {}
    for key in TopologicalSorter(graph).static_order():
        deps = graph[key]
        ancestors[key] = deps.union(*(ancestors[dep] for dep in deps))
        required = {other for other, stage in stages.items() if stage < stages[key]}
        require(required <= ancestors[key], f"{key} bypasses an earlier district wave")


def baseline_lots(plan, survey, new_lots=()):
    """Released lots only. Buildings this plan adds are checked through the design file instead."""
    return {k: v for k, v in template(survey)["original"].items() if k not in new_lots or k in plan["original"]}


def check_design(plan, plan_path, survey):
    """From schema 3, a plan passes only when its design file leaves nothing for a builder to decide."""
    require(plan.get("schemaVersion") == 3, "Production requires schema 3")
    require(plan.get("design"), "Name the settled design file")
    path = plan_path.with_name(plan["design"])
    require(path.is_file(), "Missing settled design " + path.name)
    design = load(path)
    require(set(design["newLots"]) == set(plan["protection"]) - set(plan["original"]),
            "New lots must match the additions in protection")
    problems, _ = district_design.check(design, plan, survey, ROOT, spec_dir=path.parent)
    require(
        not problems,
        f"{len(problems)} undecided or unworkable items in {path.name}\n  " + "\n  ".join(problems[:60]),
    )
    return design


def check_proof_plan(plan):
    witnesses = plan.get("environmentalWitnesses", [])
    require(witnesses, "Need matched environmental witnesses")
    for w in witnesses:
        require(sorted(w["conditions"]) == ["clear", "night", "rain", "snow"],
                "Require matched clear/rain/snow/night at " + w["id"])
    labels = [c["id"] for c in plan["referenceViews"]]
    labels += ["env_" + w["id"] for w in witnesses]
    labels += [f"detail_{z}_{d}cm" for z in plan["studies"] for d in routes.DETAIL_DISTANCES]
    require(len(set(labels)) == len(labels), "Duplicate camera ID")
    for camera in [*plan["referenceViews"], *witnesses, *plan["studies"].values()]:
        required = camera.get("requiredFeatures")
        subject = camera.get("expectedSubjectId")
        must = camera.get("mustShow")
        require(isinstance(subject, str) and subject.strip() and isinstance(must, list)
                and subject in must and all(isinstance(k, str) and k.strip() for k in must)
                and isinstance(required, list) and required and all(isinstance(f, str) and f.strip() for f in required)
                and 0 <= camera.get("maxOcclusion", -1) < 1, "Incomplete camera proof contract")
        require(math.isfinite(camera.get("pitchDeg", -5)), "Invalid camera pitch")
        require(all(camera.get(k, 75) == 75 for k in ("hfovDeg", "fovDeg", "fov")),
                "District captures use the fixed 75 degree horizontal field of view")


def generate(plan, survey, design=None):
    check_plan(plan, survey)
    yield from _capture_scripts(plan, active_survey(plan, survey), design)


def _capture_scripts(plan, scoped, design=None):
    """Build bounded engine scripts from the selected streets and camera inventory."""
    cameras = list(plan["referenceViews"])
    if design and (design["rooms"] or design["upperRooms"]):
        spaces, lots = district_design.spaces_for(design, sj.load_layout(ROOT))
        for key, room in {**design["rooms"], **design["upperRooms"]}.items():
            space = spaces[key]
            cam = district_design.room_camera(key, room, space, lots[space["buildingId"]])
            cameras.append(dict(id=cam["id"], eyeCm=cam["eye"], yawDeg=cam["yaw"], pitchDeg=cam["pitch"],
                                expectedSubjectId=key, requiredFeatures=list(room["roles"]), maxOcclusion=0.5))
    scoped = dict(scoped, baselineCameras=cameras, studies=plan["studies"])
    for phase in ("day", "dusk", "night"):
        yield from routes.paginate_script(routes.script(scoped, phase))
    yield from routes.paginate_script(routes.script(scoped, "day", preset="Low"))
    if plan.get("environmentalWitnesses"):
        effects = (design or {}).get("life", [])
        witnesses = [dict(w, life=[r for r in effects if r["witness"] == w["id"]])
                     for w in plan["environmentalWitnesses"]]
        for env_script in routes.environmental_scripts(scoped, witnesses):
            yield from routes.paginate_script(env_script)


def inventory(checks):
    result = {}
    for check in checks:
        pose = None
        for step in check["steps"]:
            if step["op"] == "set_camera_pose":
                pose = step
            if step["op"] in routes.EVIDENCE_OPS:
                name = step["output"]
                require(
                    name not in result and Path(name).name == name, "Invalid or duplicate capture " + name
                )
                result[name] = dict(
                    check=check["id"],
                    pose=pose,
                    step=step,
                    size=check["resolution"],
                    phase=check.get("phase"),
                    weather=check.get("weather", "clear"),
                    preset=check.get("preset"),
                )
    return result


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _parse_check_parts(expected):
    parts = expected["check"].split("-")
    preset = expected.get("preset") or parts[-1]
    phase = expected.get("phase")
    weather = expected.get("weather", "clear")
    if not phase:
        if len(parts) >= 5 and parts[-2] in routes.WEATHERS:
            weather = parts[-2]
            phase = parts[-3]
        else:
            phase = parts[-2]
    return phase, weather, preset


def inspect_subject(meta, step, weather, phase, *, defer=False):
    """Engine measurements are authoritative. Missing visual observations require signed image review."""
    needed = {}
    if step.get("expectedSubjectId"):
        needed["observedSubjectId"] = ""
    if step.get("requiredFeatures"):
        needed["visibleFeatures"] = []
    if step.get("maxOcclusion") is not None:
        needed["occlusionRatio"] = None
    if step.get("expectedLife"):
        needed["lifeObserved"] = {}
    if "sheltered" in step:
        needed["sheltered"] = None
        if weather == "rain" and step["sheltered"]:
            needed["wetSurfaceDetected"] = None
        if weather == "snow":
            needed["stretchedSlopeDetected"] = None
        if phase == "night":
            needed["clippedHighlightRatio"] = None
    missing = {k: v for k, v in needed.items() if meta.get(k) is None}
    for k in needed:
        if k in missing:
            continue
        value = meta[k]
        if k == "observedSubjectId":
            require(value == step["expectedSubjectId"], "Wrong subject captured")
        elif k == "visibleFeatures":
            require(isinstance(value, list) and set(step["requiredFeatures"]) <= set(value),
                    "Missing required visible features")
        elif k == "occlusionRatio":
            require(type(value) in (float, int) and 0 <= value <= step["maxOcclusion"], "Subject occluded beyond maxOcclusion")
        elif k == "lifeObserved":
            require(isinstance(value, dict) and set(value) == set(step["expectedLife"])
                    and all(isinstance(note, str) and len(note.strip()) >= 12 for note in value.values())
                    and meta.get("lifeMatches") is True, "Missing or incorrect time/weather response")
        elif k == "sheltered":
            require(value is step[k], "Incorrect shelter state")
        elif k == "wetSurfaceDetected":
            require(value is False, "Covered surface showed wet reflection")
        elif k == "stretchedSlopeDetected":
            require(value is False, "Stretched terrain slope / snow ramp defect")
        elif k == "clippedHighlightRatio":
            require(type(value) in (float, int) and 0 <= value <= 0.25, "Blown-out lighting highlights")
    if not defer:
        require(not missing, "Missing observations " + ", ".join(missing))
    return missing


def validate_file(path, expected, *, defer=False):
    step = expected["step"]
    if step["op"] == "follow_route":
        trace = load(path)
        pts = trace["samples"]
        require(
            trace["completed"]
            and trace["routeId"] == step["routeId"]
            and trace["sampleCount"] == len(pts)
            and len(pts) > 1,
            "Incomplete walk",
        )
        cursor = 0
        for target in step["waypointsCm"]:
            while cursor < len(pts) and math.dist(pts[cursor]["posCm"], target) > 100:
                cursor += 1
            require(cursor < len(pts), "Walk missed waypoint")
    else:
        from PIL import Image

        meta = load(path.with_suffix(".meta.json"))
        phase, weather, preset = _parse_check_parts(expected)
        require(
            meta["checkId"] == expected["check"]
            and meta["filename"] == path.name
            and not meta["lensBlocked"]
            and meta["graphicsQualityPreset"] == preset,
            "Wrong capture, preset or blocked lens",
        )
        if "effectivePreset" in meta:
            require(meta["effectivePreset"] == preset, "Effective renderer preset mismatch")
        require(meta["clock"]["tickInDay"] == routes.PHASES[phase], "Incorrect time")
        observed = meta.get("weather")
        require(isinstance(observed, dict), "Missing engine weather metadata")
        state = observed.get("state")
        require(isinstance(state, str) and state.casefold() == weather.casefold(), "Incorrect weather state")
        if weather in ("rain", "snow"):
            intensity = observed.get(weather)
            require(
                type(intensity) in (int, float) and 0 < intensity <= 1,
                "Missing or invalid " + weather + " intensity",
            )
        if step.get("sheltered") is True and meta.get("wetSurfaceDetected") is True:
            require(False, "Covered surface showed wet reflection")
        if meta.get("stretchedSlopeDetected") is True:
            require(False, "Stretched terrain slope / snow ramp defect")
        if meta.get("clippedHighlightRatio") is not None:
            require(float(meta["clippedHighlightRatio"]) <= 0.25, "Blown-out lighting highlights")
        pending = inspect_subject(meta, step, weather, phase, defer=defer)
        if meta.get("subjectBoundsCoverage") is not None:
            require(float(meta["subjectBoundsCoverage"]) > 0.0, "Subject bounds not visible in frame")

        cam = meta["cameraPose"]
        pose = expected["pose"]
        if step.get("expectedSubjectId"):
            require(abs(cam.get("fovDeg", 0) - 75) < 0.5, "Missing or changed proof field of view")
        require(
            math.dist([cam["eye" + axis + "Cm"] for axis in "XYZ"], [pose[k] for k in "xyz"]) <= 20
            and abs(cam["pitchDeg"] - pose["pitch"]) < 2
            and abs((cam["yawDeg"] - pose["yaw"] + 180) % 360 - 180) < 2,
            "Camera moved",
        )
        with Image.open(path) as image:
            require(image.format == "PNG" and list(image.size) == expected["size"], "Wrong image size")
            image.verify()
        return pending


def validate_pt29_presets(records, expected_presets=PT29_PRESETS):
    """Reject PT-29 sweeps whose effective renderer preset fails to change across targets."""
    require(isinstance(records, list) and len(records) >= len(expected_presets), "Incomplete PT-29 preset sweep")
    seen_requested = set()
    seen_effective = set()
    for rec in records:
        require(isinstance(rec, dict), "Invalid PT-29 record")
        req_p = rec.get("requestedPreset") or rec.get("targetPreset")
        eff_p = rec.get("effectivePreset")
        require(req_p and eff_p, "Missing requested or effective preset in PT-29 record")
        require(req_p in expected_presets and not rec.get("obstructed"), "Unknown or obstructed PT-29 preset")
        require(
            eff_p == req_p,
            f"False preset evidence: requested {req_p} but renderer reported {eff_p}",
        )
        seen_requested.add(req_p)
        seen_effective.add(eff_p)
    missing = set(expected_presets) - seen_requested
    require(not missing, "Missing PT-29 preset tiers: " + ", ".join(sorted(missing)))
    require(len(seen_effective) >= len(expected_presets), "Repeated effective preset across PT-29 comparison")
    return sorted(seen_effective)


def reconcile_changed_set(plan, survey, captured_files, exclusions=None):
    """Verify every changed/active enterable building and street has approach + interior/reverse proof."""
    exclusions = exclusions or plan.get("changedExclusions") or {}
    scoped = active_survey(plan, survey)
    captured = set(captured_files)
    expected_original = {
        r["id"]: lot_digest(r) for r in survey["entities"].get("lots", []) if r["kind"] in ("Landmark", "Modular")
    }
    scope_mode = plan.get("scopeMode", "district")
    missing = []

    def _excluded(item_id):
        exc = exclusions.get(item_id)
        if not exc:
            return False
        require(
            isinstance(exc, dict)
            and str(exc.get("reason") or "").strip()
            and str(exc.get("owner") or "").strip()
            and str(exc.get("evidence") or "").strip(),
            "Incomplete exclusion record for " + item_id,
        )
        return True

    for lot in scoped["entities"].get("lots", []):
        if lot["kind"] not in ("Modular", "Landmark"):
            continue
        lid = lot["id"]
        mode = plan["protection"].get(lid, "open")
        changed = (
            scope_mode == "street"
            or mode in ("open", "conditional")
            or expected_original.get(lid) != plan.get("original", {}).get(lid)
        )
        if not changed or _excluded(lid):
            continue
        for suffix in (f"-{lid}_approach.png", f"-{lid}_inside.png"):
            if not any(name.endswith(suffix) for name in captured):
                missing.append(lid + suffix.split(lid, 1)[1])

    for street in scoped["coverage"]["streets"]:
        sid = street["id"]
        if not street.get("samples") or _excluded(sid):
            continue
        for direction in ("_forward.png", "_reverse.png"):
            if not all(
                any(name.endswith(s["id"] + direction) for name in captured)
                for s in street["samples"]
            ):
                missing.append(sid + direction)

    require(not missing, "Changed-set coverage incomplete: " + ", ".join(missing))
    return True


def record(folder, checks, commit, *, defer=False):
    pending, proofs, subjects = {}, {}, {}
    assets = {}
    metadata = {}
    errors = {}
    for name, expected in inventory(checks).items():
        path = folder / name
        try:
            missing = validate_file(path, expected, defer=defer)
            if missing:
                pending[name] = missing
                meta = load(path.with_suffix(".meta.json"))
                proofs[name] = dict(step=expected["step"], weather=expected["weather"], phase=expected["phase"],
                                    observed={k: v for k, v in meta.items() if v is not None})
            if path.suffix == ".png":
                subjects[name] = expected["step"].get("subjectId")
            assets[name] = sha(path)
            if path.suffix == ".png":
                metadata[name] = sha(path.with_suffix(".meta.json"))
        except (OSError, KeyError, TypeError, ValueError, SyntaxError) as exc:
            errors[name] = str(exc)
    return dict(
        commit=commit, pending=pending, proofs=proofs, subjects=subjects, required=len(assets) + len(errors), captured=assets, metadata=metadata, errors=errors
    )


def score(scores):
    require(
        set(scores) == set(WEIGHTS) and all(type(n) is int and 4 <= n <= 5 for n in scores.values()),
        "Every category must score 4 or 5",
    )
    total = sum(scores[k] * weight for k, weight in WEIGHTS.items()) / 5
    require(total >= 85, f"Insufficient score {total}")
    return total


def risk_ids(survey):
    cov = survey["coverage"]
    risks = {g["id"] for g in cov["gaps"]} | {c["id"] for c in cov["cells"] if c["candidate"] == "empty"}
    risks.update(
        s["id"]
        for r in cov["streets"]
        for s in r["samples"]
        if not s["propBands"][0] or any(s[k]["flag"] or "repeatOf" in s[k] for k in ("left", "right"))
    )
    risks.update(r["id"] for r in cov["buildings"] if r["nearbySameKit"])
    return risks


def review(plan, survey, receipt, findings, manifest, commit):
    scoped = active_survey(plan, survey)
    require(receipt["commit"] == manifest["commit"] == commit, "Stale evidence")
    require(not manifest["errors"] and manifest["required"] > 0, "Missing or invalid captures")
    require(
        receipt.get("releaseDecision") != "released_by_exception" and not receipt.get("waived"),
        "Waived or exception release cannot be marked artistically accepted",
    )
    assets = set(manifest["captured"])
    require(
        set(receipt["inspected"]) == assets and len(assets) == manifest["required"], "Unreviewed evidence"
    )
    require(
        receipt["designer"]
        and receipt["reviewer"]
        and receipt["designer"] != receipt["reviewer"]
        and receipt["reviewer"] not in {z["owner"] for z in plan["zones"].values()},
        "Independent review required",
    )
    for key in ("designerVerdict", "coldVerdict", "physical", "regression", "code"):
        require(receipt[key] == "PASS", "Outstanding " + key)
    require(set(receipt["zones"]) == set(plan["zones"]), "Missing zone reviews")
    for key, zone in receipt["zones"].items():
        for distance in routes.DETAIL_DISTANCES:
            observation = zone["detailReview"][str(distance)]
            require(
                observation["view"] in assets
                and observation["view"].endswith(f"-detail_{key}_{distance}cm.png")
                and all(
                    isinstance(observation.get(k), str) and observation[k].strip()
                    for k in ("wear", "activity")
                ),
                f"Missing lived-in review {key} {distance}cm",
            )
        require(zone["livedInVerdict"] == "PASS", "Sterile or staged zone " + key)
        score(zone["scores"])
        require(
            zone["blindReading"] and zone["beforeReveal"] is True and zone["matchesBrief"] is True,
            "Blind activity review incomplete",
        )
        require(
            set(zone["scales"]) == {"L1", "L2", "L3", "L4", "L5"} and all(zone["scales"].values()),
            "Missing scales",
        )
    images = {f for f in assets if f.endswith(".png")}
    observations = receipt.get("observations", {})
    for name in manifest.get("pending", {}):
        row = observations.get(name, {})
        require(row.get("imageSha256") == manifest["captured"][name] and str(row.get("note") or "").strip(),
                "Missing independent visual evidence for " + name)
        expected = manifest["proofs"][name]
        inspect_subject({**row, **expected["observed"]}, expected["step"], expected["weather"], expected["phase"])
    for cam in plan.get("referenceViews", []):
        if cam.get("requiredFeatures"):
            conf = (receipt.get("cameraConfirmations") or {}).get(cam["id"])
            require(
                isinstance(conf, dict)
                and conf.get("confirmed") is True
                and conf.get("view") in images
                and manifest.get("subjects", {}).get(conf["view"]) == cam["id"]
                and str(conf.get("note") or "").strip(),
                "Missing semantic framing confirmation for " + cam["id"],
            )
    for k, count in WORST.items():
        choices = receipt["weakest"][k]
        require(
            len(choices) >= count and set(choices) <= images and all(choices.values()), "Missing weakest " + k
        )
    risks = risk_ids(scoped)
    require(
        risks <= set(receipt["dispositions"]), "Missing land, frontage, density or repetition dispositions"
    )
    for key, item in receipt["dispositions"].items():
        require(
            item["why"] and item["view"] in images and item["status"] in ("corrected", "intentional"), key
        )
    for key, finding in findings.items():
        fix = receipt["resolutions"].get(key, {})
        require(
            fix.get("status") in ("corrected", "intentional", "independently_verified")
            and fix.get("view") in images
            and fix.get("reason")
            and fix.get("verifiedBy") == receipt["reviewer"]
            and _independent(fix.get("verifiedBy"), finding.get("history") or [finding]),
            "Open finding " + key,
        )
    return "ARTISTICALLY ACCEPTED"


def check_wave(folder, wave, revision=None):
    path = folder / (wave + ".json")
    data = load(path)
    require(
        data["wave"] == wave
        and data["verdict"] == "PASS"
        and data["reviewer"] != data["author"]
        and data["reviewer"]
        and data["author"]
        and data["revision"],
        wave + " lacks approval",
    )
    if revision:
        require(data["revision"] == revision, wave + " approval is stale")
    require(data["views"], wave + " needs repeatable visual comparisons")
    for view in data["views"]:
        require(view["camera"] and view["observation"] and view["change"], "Incomplete critique")
        for state in ("before", "after"):
            artifact = (folder / view[state]).resolve()
            require(
                artifact.is_relative_to(folder.resolve())
                and artifact.stat().st_size > 0
                and sha(artifact) == view[state + "Sha256"],
                "Invalid " + state + " evidence",
            )
        require(view["beforeSha256"] != view["afterSha256"], "Identical revision images")
    return data


def _independent(reviewer, records):
    return isinstance(reviewer, str) and reviewer.strip() and all(
        reviewer.strip().casefold() != item["owner"].strip().casefold() for item in records
    )


def _finding_order(path):
    # The ticket prefix is not chronological. Retries can follow later waves.
    stamp = re.search(r"(\d{8}-\d{6})", path.stem)
    return (stamp.group() if stamp else "", path.name)


def finding_index(folder):
    """Keep each report intact and expose the most recent description to reviewers."""
    result = {}
    for path in sorted((folder / "findings").glob("*.json"), key=_finding_order):
        records = load(path)
        require(isinstance(records, list), "Invalid findings in " + path.name)
        for finding in records:
            require(
                isinstance(finding, dict) and all(
                    isinstance(finding.get(k), str) and finding[k].strip()
                    for k in ("id", "location", "owner", "summary", "severity", "source")
                ),
                "Incomplete finding in " + path.name,
            )
            status = finding.get("status", "open")
            require(status in FINDING_STATUSES, "Invalid finding status " + str(status))
            key = finding["id"]
            history = result.get(key, {}).get("history", [])
            if status == "independently_verified":
                # A worker report cannot substitute for a review of this capture.
                reviewer = finding.get("verifiedBy")
                view = finding.get("view")
                require(_independent(reviewer, [*history, finding])
                        and isinstance(view, str) and view.endswith(".png") and Path(view).name == view,
                        "Unauthorized closure of " + key)
            history.append(dict(finding, status=status))
            result[key] = dict(finding, status=status, history=history)
    return result


def reopen(folder, wave, reason):
    require(wave in WAVES and reason and reason.strip(), "Reopening needs --wave and --reason")
    history = folder / "reopened"
    history.mkdir(exist_ok=True, parents=True)
    target = Path(tempfile.mkdtemp(prefix=wave + "-", dir=history))
    save(target / "reason.json", dict(wave=wave, reason=reason))
    for name in WAVES[WAVES.index(wave) :]:
        approval = folder / (name + ".json")
        if approval.is_file():
            approval.rename(target / approval.name)


def anonymous_packet(run, plan, survey, checks):
    # Only neutral group and sequence numbers go to the reviewer.
    scoped = active_survey(plan, survey)
    points = [
        (s["xyz"][:2], plan["routes"][r["id"]]) for r in scoped["coverage"]["streets"] for s in r["samples"]
    ]
    aliases = {k: f"Z{i}" for i, k in enumerate(sorted(plan["zones"]), 1)}
    directory = run / "anonymous"
    directory.mkdir()
    lookup = {}
    for i, (name, item) in enumerate(inventory(checks).items()):
        if not name.endswith(".png"):
            continue
        pose = item["pose"]
        zone = min(points, key=lambda p: math.dist(p[0], [pose["x"], pose["y"]]))[1]
        neutral = aliases[zone] + f"/{i:06}.png"
        target = directory / neutral
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(run / "captures" / name, target)
        lookup[neutral] = name
    save(run / "private-key.json", dict(zones=aliases, views=lookup))


def execute(args):
    if args.action == "exceptions":
        reg = load_exceptions(ROOT, area=getattr(args, "area", None))
        print(json.dumps(reg, indent=2, ensure_ascii=False))
        return
    if args.action == "pt29":
        require(getattr(args, "pt29_file", None) is not None, "Pass --pt29-file")
        data = load(args.pt29_file)
        records = data.get("records", data) if isinstance(data, dict) else data
        tiers = validate_pt29_presets(records)
        print("PT-29 effective presets verified:", ", ".join(tiers))
        return

    folder = args.evidence.resolve()
    plan_path = args.plan
    if args.action == "template":
        require(args.area, "Pass --area D1..D6")
        survey = audit(args.area)
        require(not plan_path.exists(), "Refusing to replace a plan")
        scope_mode = getattr(args, "scope", "district") or "district"
        street_ids = [s.strip() for s in (getattr(args, "streets", "") or "").split(",") if s.strip()]
        plan = template(survey, scope_mode=scope_mode, street_ids=street_ids or None)
        plan["design"] = plan_path.name.replace("-district.json", "") + "-design.json"
        design_path = plan_path.with_name(plan["design"])
        require(not design_path.exists(), "Refusing to replace a design")
        save(plan_path, plan)
        save(design_path, district_design.template(plan, survey))
        save(folder / "survey.json", survey)
        return
    if args.action == "reopen":
        reopen(folder, args.wave, args.reason)
        return
    plan = load(plan_path)
    require(plan.get("schemaVersion") == 3, "Production requires schema 3 and a settled design")
    survey = audit(plan["area"])
    reg = None if getattr(args, "no_exceptions", False) else load_exceptions(ROOT, area=plan["area"])
    check_plan(plan, survey, args.action != "plan", exceptions_registry=reg)
    if args.action == "technical":
        check_wave_dependencies(plan, plan_path, require_graph=getattr(args, "rolling", False))
    if args.action in ("plan", "technical"):
        design = check_design(plan, plan_path, survey)
        require(
            plan["original"] == baseline_lots(plan, survey, design.get("newLots", ())),
            "Baseline lot inventory has changed",
        )
        if plan.get("scopeMode", "district") == "district":
            full_reg = load_exceptions(ROOT, area=plan["area"])
            if not full_reg["streetReceipts"]:
                print(
                    f"ADVISORY: No verified representative-street receipt on record for {plan['area']} yet."
                )
        return
    design_path = plan_path.with_name(plan["design"])
    design = load(design_path)
    require(set(design["newLots"]) == set(plan["protection"]) - set(plan["original"]),
            "Approved infill inventory changed")
    if args.action == "wave":
        require(args.wave, "Pass --wave")
        prior = check_wave(folder, args.wave)
        require(
            re.fullmatch("[0-9a-f]{40}", prior["revision"])
            and not subprocess.run(
                ["git", "merge-base", "--is-ancestor", prior["revision"], "HEAD"], cwd=ROOT
            ).returncode,
            "Wave approval unrelated to current ticket",
        )
        return
    require(design["previews"].get("designSha256") == district_design.proof_digest(design, plan),
            "Design, plan or proof cameras changed since approval")
    require(set(design["newLots"]) <= {lot["id"] for lot in survey["entities"]["lots"]},
            "Approved infill is absent from the candidate")
    checks = list(generate(plan, survey, design))
    reconcile_changed_set(plan, survey, inventory(checks))
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    run = folder / revision
    if args.action == "prepare":
        require(not (run / "packaged.json").exists(), "Archive the previous run first")
        scoped = active_survey(plan, survey)
        save(run / "plan.json", plan)
        save(run / "design.json", design)
        save(
            run / "review-template.json",
            dict(
                commit=revision,
                designer="",
                reviewer="",
                designerVerdict="",
                coldVerdict="",
                physical="",
                code="",
                regression="",
                manifestSha256="",
                inspected=[],
                observations={},
                cameraConfirmations={
                    c["id"]: dict(confirmed=False, view="", note="")
                    for c in plan.get("referenceViews", [])
                    if c.get("requiredFeatures")
                },
                weakest={k: {} for k in WORST},
                resolutions={},
                dispositions={k: dict(why="", view="", status="") for k in sorted(risk_ids(scoped))},
                zones={
                    k: dict(
                        scores=dict.fromkeys(WEIGHTS, 0),
                        livedInVerdict="",
                        detailReview={
                            str(n): dict(view="", wear="", activity="") for n in routes.DETAIL_DISTANCES
                        },
                        scales=dict.fromkeys(("L1", "L2", "L3", "L4", "L5"), ""),
                        blindReading="",
                        beforeReveal=False,
                        matchesBrief=False,
                    )
                    for k in plan["zones"]
                },
            ),
        )
        save(run / "survey.json", survey)
        for script in checks:
            script_path = run / "scripts" / (script["id"] + ".json")
            save(script_path, script)
            require(
                script_path.stat().st_size < routes.HARD_SCRIPT_JSON_CAP_BYTES,
                f"Generated script {script_path.name} exceeds 64 KiB cap",
            )
        save(run / "required.json", inventory(checks))
        save(run / "open.json", finding_index(folder))
        print("Required assets", len(inventory(checks)), run)
        return
    require(load(run / "required.json") == inventory(checks), "Changed scripts or route plan")
    require(
        load(run / "plan.json") == plan and load(run / "design.json") == design and load(run / "survey.json") == json.loads(json.dumps(survey)),
        "Changed plan or survey",
    )
    if args.action == "run":
        require(args.package is not None, "Pass --package with the staged Windows directory")
        district_capture.launch(args.package, run, checks, revision, sha, load, save)
    manifest = record(run / "captures", checks, revision, defer=True)
    package = load(run / "packaged.json")
    require(
        package["commit"] == revision
        and package.get("buildManifestVerified") is True
        and re.fullmatch("[a-f0-9]{64}", package.get("buildManifestSha256", ""))
        and package["files"]
        and package["scripts"] == {c["id"]: sha(run / "scripts" / (c["id"] + ".json")) for c in checks}
        and all(load(run / "scripts" / (c["id"] + ".json")) == c for c in checks),
        "Stale package record",
    )
    manifest.update(designSha256=sha(run / "design.json"), packageSha256=sha(run / "packaged.json"), planSha256=sha(run / "plan.json"))
    if args.action in ("collect", "run"):
        save(run / "manifest.json", manifest)
        save(run / "observations-template.json", {
            name: dict(**fields, note="", imageSha256=manifest["captured"][name],
                       **({"lifeMatches": False} if "lifeObserved" in fields else {}))
            for name, fields in manifest["pending"].items()
        })
        print("Valid captures", len(manifest["captured"]), "of", manifest["required"])
        if manifest["pending"]:
            print("Independent observations required before acceptance:", len(manifest["pending"]))
        require(not manifest["errors"], "See manifest.json for missing evidence")
        reconcile_changed_set(plan, survey, manifest["captured"])
        return
    require(manifest == load(run / "manifest.json"), "Changed evidence")
    if args.action == "viewer":
        review_data = load(run / "review.json") if (run / "review.json").is_file() else None
        stages_data = load(run / "stages.json") if (run / "stages.json").is_file() else None
        out = district_viewer.build_comparison_viewer(
            run, plan, manifest, finding_index(folder), review=review_data, stages=stages_data
        )
        print("Viewer generated:", out)
        return
    if args.action == "packet":
        anonymous_packet(run, plan, survey, checks)
        return
    if args.action == "blind":
        raw = load(run / "reading.json")
        require(
            raw["reviewer"]
            and set(raw["zones"]) == set(plan["zones"])
            and all(isinstance(v, str) and v.strip() for v in raw["zones"].values()),
            "Incomplete blind reading",
        )
        with (run / "blind.json").open("x", encoding="utf8") as stream:
            json.dump(dict(reading=raw, manifestSha256=sha(run / "manifest.json")), stream)
        return
    for w in WAVES:
        r = check_wave(folder, w, revision if w == "acceptance" else None)
        require(
            re.fullmatch("[0-9a-f]{40}", r["revision"])
            and not subprocess.run(
                ["git", "merge-base", "--is-ancestor", r["revision"], revision], cwd=ROOT
            ).returncode,
            "Unrelated wave",
        )
    verdict = load(run / "review.json")
    require(verdict["manifestSha256"] == sha(run / "manifest.json"), "Review predates evidence")
    blind = load(run / "blind.json")
    require(
        blind["manifestSha256"] == verdict["manifestSha256"]
        and blind["reading"]["reviewer"] == verdict["reviewer"]
        and blind["reading"]["zones"] == {k: v["blindReading"] for k, v in verdict["zones"].items()},
        "Reading changed after reveal",
    )
    reconcile_changed_set(plan, survey, manifest["captured"])
    result = review(plan, survey, verdict, finding_index(folder), manifest, revision)
    if args.action == "benchmark":
        save(
            run / "benchmark.json",
            dict(
                commit=revision,
                area=plan["area"],
                scopeMode=plan.get("scopeMode", "district"),
                reviewSha256=sha(run / "review.json"),
                manifestSha256=sha(run / "manifest.json"),
                scores={k: score(v["scores"]) for k, v in verdict["zones"].items()},
            ),
        )
    print(result)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "action",
        choices=(
            "exceptions",
            "pt29",
            "template",
            "plan",
            "technical",
            "wave",
            "reopen",
            "packet",
            "prepare",
            "run",
            "collect",
            "viewer",
            "blind",
            "verify",
            "benchmark",
        ),
    )
    cli.add_argument("--package", type=Path)
    cli.add_argument("--area")
    cli.add_argument("--scope", choices=SCOPE_MODES, default="district")
    cli.add_argument("--streets", default="")
    cli.add_argument("--reason")
    cli.add_argument("--rolling", action="store_true", help="Require the matching schema 2 graph")
    cli.add_argument("--wave", choices=WAVES)
    cli.add_argument("--plan", type=Path)
    cli.add_argument("--evidence", type=Path)
    cli.add_argument("--pt29-file", type=Path)
    cli.add_argument("--no-exceptions", action="store_true")
    args = cli.parse_args()
    if args.action not in ("exceptions", "pt29"):
        if args.plan is None or args.evidence is None:
            cli.error("--plan and --evidence are required for " + args.action)
    try:
        execute(args)
    except (
        OSError,
        TypeError,
        ValueError,
        KeyError,
        IndexError,
        StopIteration,
        subprocess.SubprocessError,
    ) as exc:
        cli.exit(1, f"DISTRICT BLOCKED - {exc}\n")
    print("DISTRICT", args.action, "PASS")


if __name__ == "__main__":
    main()
