"""Wave 2 D2 SubZone_D plugin hook (South Canal Produce & Hawker Strip & Milling Court; ARCH-007).

Owns exclusively:
- Read-only connective reuse (zero FBX edits):
  * CONN_D2_067 (Western Produce-Sorting Arcade reusing SM_Conn_MarketArcade_03.fbx read-only)
  * CONN_D2_068 (South-Produce Courtyard Stone Well reusing SM_Conn_CivicFocal_08.fbx read-only)
  * Strict zero edits to frozen protected CONN_D2_022 (SM_Conn_MarketArcade_04.fbx),
    BLD_D2_065_Front, BLD_D2_065 rooms, and SCN_D2_26.
- Explicit non-modulo 3-layer interior recipes for all 24 rooms across 13 SubZone_D buildings
  (BLD_D2_058..064, BLD_D2_066..069, BLD_D2_094..095; preserving Counter & Shelves on all
  11 hasOpenFrontCounter rooms and clear floor_fixture bays on all 13 ground-floor rooms).
- Explicit non-modulo 30-seconds-ago stall & scene compositions for all 24 SubZone_D stalls
  (STL_D2_004..084 step 4 + STL_D2_096..098) and all 12 editable SubZone_D scenes
  (SCN_D2_19..25, 27..29, 41..42) with surveyed <= 1.0 cm ground bearings.
- SubZone_D site items: CONN_D2_067 beam lanterns & sheltered sorting edge, LNK_Port_WaterStair_02
  paused barge hampers, CONN_D2_068 stone well rim dipper & milling courtyard vignette,
  BLD_D2_094/095 milling/melon-crate thresholds, and South Canal storefront lanterns.
- Locked Cycles critique cameras anchored on C6_SubZone_D + 2-3 m water-stair, well-court,
  arcade-threshold, plan, 18:30 dusk, and 23:00 night views.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

SUBZONE_ID = "d"
OWNED_CONNECTIVES: Tuple[str, ...] = ()
OWNED_LANDMARKS: Tuple[str, ...] = ()

# SubZone_D owned buildings (13 buildings, 24 rooms, 11 open storefronts).
# Explicitly excludes protected silk shop BLD_D2_065.
SUBZONE_D_BUILDINGS: Tuple[str, ...] = (
    "BLD_D2_058",
    "BLD_D2_059",
    "BLD_D2_060",
    "BLD_D2_061",
    "BLD_D2_062",
    "BLD_D2_063",
    "BLD_D2_064",
    "BLD_D2_066",
    "BLD_D2_067",
    "BLD_D2_068",
    "BLD_D2_069",
    "BLD_D2_094",
    "BLD_D2_095",
)


def build_meshes(ctx: Dict[str, Any]) -> bool:
    """SubZone_D reuses existing connectives read-only; returns False."""
    _ = ctx
    return False


# ---------------------------------------------------------------------------
# SubZone_D Explicit Non-Modulo 3-Layer Interiors (24 rooms across 13 lots)
# Columns: (main_or_counter, seat, shelf, work_or_side,
#           func_a, func_b, inc_a, inc_b, inc_c, inc_yaws)
# ---------------------------------------------------------------------------
_ROOM_RECIPES: Dict[str, Tuple[Any, ...]] = {
    # New Wave 2 Milling Court & Broker Inn (BLD_D2_094..095)
    "BLD_D2_094_Sp_01": (
        "SM_Int_Furniture_05", "SM_Int_Furniture_02", "SM_Int_Furniture_04", "SM_Int_Furniture_01",
        "SM_Int_Decor_04", "SM_Int_Decor_12",
        "SM_Trace_Meal_09", "SM_Trace_Ceramic_18", "SM_Trace_Wear_04",
        (-16, 19, -11),
    ),
    "BLD_D2_094_Sp_02": (
        "SM_Int_Furniture_13", "SM_Int_Furniture_14", "SM_Int_Furniture_16", "SM_Int_Furniture_17",
        "SM_Int_Decor_08", "SM_Int_Decor_15",
        "SM_Trace_Textile_04", "SM_Trace_Ceramic_12", "SM_Trace_Wear_07",
        (14, -21, 12),
    ),
    "BLD_D2_095_Sp_01": (
        "SM_Int_Furniture_07", "SM_Int_Furniture_08", "SM_Int_Furniture_10", "SM_Int_Furniture_11",
        "SM_Int_Decor_05", "SM_Int_Decor_11",
        "SM_Trace_Document_05", "SM_Trace_Ceramic_04", "SM_Trace_Personal_04",
        (-19, 13, -15),
    ),
    "BLD_D2_095_Sp_02": (
        "SM_Int_Furniture_19", "SM_Int_Furniture_20", "SM_Int_Furniture_22", "SM_Int_Furniture_23",
        "SM_Int_Decor_09", "SM_Int_Decor_17",
        "SM_Trace_Meal_06", "SM_Trace_Ceramic_09", "SM_Trace_Meal_08",
        (17, -14, 22),
    ),
    # South Canal North Bank West Produce & Tally Row (BLD_D2_058..064)
    "BLD_D2_058_Sp_01": (
        "SM_Int_Furniture_11", "SM_Int_Furniture_08", "SM_Int_Furniture_10", "SM_Int_Furniture_07",
        "SM_Int_Decor_03", "SM_Int_Decor_14",
        "SM_Trace_Meal_02", "SM_Trace_Document_03", "SM_Trace_Wear_02",
        (15, -18, 9),
    ),
    "BLD_D2_058_Sp_02": (
        "SM_Int_Furniture_25", "SM_Int_Furniture_26", "SM_Int_Furniture_28", "SM_Int_Furniture_29",
        "SM_Int_Decor_16", "SM_Int_Decor_20",
        "SM_Trace_Ceramic_03", "SM_Trace_Medicine_02", "SM_Trace_Personal_03",
        (-13, 21, -17),
    ),
    "BLD_D2_059_Sp_01": (
        "SM_Int_Furniture_17", "SM_Int_Furniture_14", "SM_Int_Furniture_16", "SM_Int_Furniture_13",
        "SM_Int_Decor_06", "SM_Int_Decor_13",
        "SM_Trace_Medicine_04", "SM_Trace_Ceramic_05", "SM_Trace_Wear_05",
        (21, -12, 16),
    ),
    "BLD_D2_060_Sp_01": (
        "SM_Int_Furniture_23", "SM_Int_Furniture_20", "SM_Int_Furniture_22", "SM_Int_Furniture_19",
        "SM_Int_Decor_07", "SM_Int_Decor_18",
        "SM_Trace_Document_06", "SM_Trace_Ceramic_07", "SM_Trace_Personal_06",
        (-17, 15, -23),
    ),
    "BLD_D2_060_Sp_02": (
        "SM_Int_Furniture_31", "SM_Int_Furniture_32", "SM_Int_Furniture_34", "SM_Int_Furniture_35",
        "SM_Int_Decor_19", "SM_Int_Decor_23",
        "SM_Trace_Document_08", "SM_Trace_Personal_07", "SM_Trace_Wear_08",
        (12, -19, 14),
    ),
    "BLD_D2_061_Sp_01": (
        "SM_Int_Furniture_05", "SM_Int_Furniture_26", "SM_Int_Furniture_28", "SM_Int_Furniture_25",
        "SM_Int_Decor_10", "SM_Int_Decor_21",
        "SM_Trace_Textile_02", "SM_Trace_Document_09", "SM_Trace_Ceramic_08",
        (-22, 11, -14),
    ),
    "BLD_D2_061_Sp_02": (
        "SM_Int_Furniture_37", "SM_Int_Furniture_38", "SM_Int_Furniture_40", "SM_Int_Furniture_41",
        "SM_Int_Decor_22", "SM_Int_Decor_26",
        "SM_Trace_Ceramic_10", "SM_Trace_Textile_05", "SM_Trace_Wear_09",
        (18, -15, 21),
    ),
    "BLD_D2_062_Sp_01": (
        "SM_Int_Furniture_29", "SM_Int_Furniture_32", "SM_Int_Furniture_34", "SM_Int_Furniture_31",
        "SM_Int_Decor_11", "SM_Int_Decor_24",
        "SM_Trace_Medicine_05", "SM_Trace_Ceramic_11", "SM_Trace_Document_10",
        (-15, 23, -10),
    ),
    "BLD_D2_062_Sp_02": (
        "SM_Int_Furniture_43", "SM_Int_Furniture_44", "SM_Int_Furniture_46", "SM_Int_Furniture_47",
        "SM_Int_Decor_25", "SM_Int_Decor_29",
        "SM_Trace_Ceramic_14", "SM_Trace_Medicine_06", "SM_Trace_Personal_09",
        (16, -13, 19),
    ),
    "BLD_D2_062_Sp_03": (
        "SM_Int_Furniture_01", "SM_Int_Furniture_02", "SM_Int_Furniture_04", "SM_Int_Furniture_03",
        "SM_Int_Decor_27", "SM_Int_Decor_30",
        "SM_Trace_Meal_05", "SM_Trace_Textile_06", "SM_Trace_Personal_10",
        (-18, 14, -12),
    ),
    "BLD_D2_063_Sp_01": (
        "SM_Int_Furniture_11", "SM_Int_Furniture_38", "SM_Int_Furniture_40", "SM_Int_Furniture_37",
        "SM_Int_Decor_14", "SM_Int_Decor_28",
        "SM_Trace_Ceramic_20", "SM_Trace_Ceramic_22", "SM_Trace_Wear_11",
        (13, -22, 15),
    ),
    "BLD_D2_063_Sp_02": (
        "SM_Int_Furniture_07", "SM_Int_Furniture_08", "SM_Int_Furniture_10", "SM_Int_Furniture_09",
        "SM_Int_Decor_31", "SM_Int_Decor_34",
        "SM_Trace_Textile_07", "SM_Trace_Personal_11", "SM_Trace_Wear_12",
        (-14, 17, -19),
    ),
    "BLD_D2_064_Sp_01": (
        "SM_Int_Furniture_17", "SM_Int_Furniture_44", "SM_Int_Furniture_46", "SM_Int_Furniture_43",
        "SM_Int_Decor_15", "SM_Int_Decor_32",
        "SM_Trace_Document_12", "SM_Trace_Ceramic_15", "SM_Trace_Meal_07",
        (20, -11, 13),
    ),
    "BLD_D2_064_Sp_02": (
        "SM_Int_Furniture_13", "SM_Int_Furniture_14", "SM_Int_Furniture_16", "SM_Int_Furniture_15",
        "SM_Int_Decor_33", "SM_Int_Decor_36",
        "SM_Trace_Ceramic_16", "SM_Trace_Personal_12", "SM_Trace_Wear_13",
        (-16, 18, -11),
    ),
    # South Canal North Bank East Produce Row (BLD_D2_066..069; BLD_D2_065 protected)
    "BLD_D2_066_Sp_01": (
        "SM_Int_Furniture_23", "SM_Int_Furniture_02", "SM_Int_Furniture_04", "SM_Int_Furniture_01",
        "SM_Int_Decor_18", "SM_Int_Decor_35",
        "SM_Trace_Meal_03", "SM_Trace_Ceramic_17", "SM_Trace_Document_13",
        (14, -17, 23),
    ),
    "BLD_D2_066_Sp_02": (
        "SM_Int_Furniture_19", "SM_Int_Furniture_20", "SM_Int_Furniture_22", "SM_Int_Furniture_21",
        "SM_Int_Decor_37", "SM_Int_Decor_40",
        "SM_Trace_Medicine_07", "SM_Trace_Ceramic_19", "SM_Trace_Personal_13",
        (-21, 12, -16),
    ),
    "BLD_D2_067_Sp_01": (
        "SM_Int_Furniture_29", "SM_Int_Furniture_08", "SM_Int_Furniture_10", "SM_Int_Furniture_07",
        "SM_Int_Decor_20", "SM_Int_Decor_38",
        "SM_Trace_Meal_04", "SM_Trace_Document_14", "SM_Trace_Wear_14",
        (17, -14, 11),
    ),
    "BLD_D2_068_Sp_01": (
        "SM_Int_Furniture_05", "SM_Int_Furniture_14", "SM_Int_Furniture_16", "SM_Int_Furniture_13",
        "SM_Int_Decor_21", "SM_Int_Decor_39",
        "SM_Trace_Textile_08", "SM_Trace_Document_15", "SM_Trace_Ceramic_23",
        (-13, 19, -15),
    ),
    "BLD_D2_068_Sp_02": (
        "SM_Int_Furniture_25", "SM_Int_Furniture_26", "SM_Int_Furniture_28", "SM_Int_Furniture_27",
        "SM_Int_Decor_41", "SM_Int_Decor_44",
        "SM_Trace_Ceramic_24", "SM_Trace_Personal_15", "SM_Trace_Wear_15",
        (19, -16, 12),
    ),
    "BLD_D2_069_Sp_01": (
        "SM_Int_Furniture_31", "SM_Int_Furniture_32", "SM_Int_Furniture_34", "SM_Int_Furniture_33",
        "SM_Int_Decor_42", "SM_Int_Decor_45",
        "SM_Trace_Ceramic_25", "SM_Trace_Document_17", "SM_Trace_Textile_09",
        (-15, 20, -13),
    ),
}


def _env(variant: str, offset: Tuple[float, float, float], yaw: int, catalog: Dict[str, Any]) -> Tuple[float, ...]:
    x, y, z = offset
    w, d, h = catalog[variant]["spanCm"]
    if yaw % 180:
        w, d = d, w
    return (x - w / 2.0, y - d / 2.0, z, x + w / 2.0, y + d / 2.0, z + h)


def _overlaps_box(a: Tuple[float, ...], b: Tuple[float, ...]) -> bool:
    return all(max(a[i], b[i]) < min(a[i + 3], b[i + 3]) - 0.001 for i in range(3))


def _place_in_room(
    variant: str,
    yaws: Tuple[int, ...],
    room_box: Tuple[float, ...],
    blocked: List[Tuple[float, ...]],
    catalog: Dict[str, Any],
    *,
    prefer_front: bool = False,
    prefer_west: bool = False,
    reserve_fixture_pad: bool = False,
) -> Tuple[Tuple[float, float, float], int] | None:
    """Deterministic greedy placement inside room clearBox respecting corridor & exclusions."""
    x0, y0, _, x1, y1, _ = room_box
    ys_front = list(range(int(y0) + 28, int(y1) - 24, 12))
    ys = ys_front if prefer_front else list(reversed(ys_front))
    xs_east = list(range(int(x1) - 24, 108, -12))
    xs_west = list(range(int(x0) + 24, -108, 12))
    xs = (xs_west + xs_east) if prefer_west else (xs_east + xs_west)
    extra = list(blocked)
    if reserve_fixture_pad:
        extra.append((x0, y0, 0, x0 + 96, y0 + 180, 340))
    for yaw in yaws:
        w, d, _ = catalog[variant]["spanCm"]
        if yaw % 180:
            w, d = d, w
        for y in ys:
            if y - d / 2.0 < y0 + 2.0 or y + d / 2.0 > y1 - 2.0:
                continue
            for x in xs:
                if x - w / 2.0 < x0 + 2.0 or x + w / 2.0 > x1 - 2.0:
                    continue
                if x - w / 2.0 < 100.0 and x + w / 2.0 > -100.0:
                    continue
                env = _env(variant, (float(x), float(y), 0.0), yaw, catalog)
                if not any(_overlaps_box(env, other) for other in extra):
                    return (float(x), float(y), 0.0), yaw
    return None


def _compose_subzone_d_room(
    space: Dict[str, Any],
    lot: Dict[str, Any],
    catalog: Dict[str, Any],
    bounds_probe: Any = None,
) -> List[Dict[str, Any]]:
    """Build explicit 3-layer room furnishings for one SubZone_D room."""
    import build_shuangjin_interiors as bi

    spec = _ROOM_RECIPES[space["id"]]
    main_var, seat_var, shelf_var, work_var, func_a, func_b, inc_a, inc_b, inc_c, inc_yaws = spec
    room_box = tuple(v - space["anchorCm"][i % 3] for i, v in enumerate(space["clearBoxCm"]))
    blocked: List[Tuple[float, ...]] = list(bi.exclusion_boxes(space, lot))
    items: List[Dict[str, Any]] = []
    placed_env: Dict[str, Tuple[float, ...]] = {}

    def top_z(variant: str) -> float:
        if callable(bounds_probe):
            val = bounds_probe(variant)
            if val is not None:
                return float(val)
        return float(catalog[variant]["spanCm"][2])

    def add_ground(
        item_id: str,
        variant: str,
        yaws: Tuple[int, ...],
        *,
        prefer_front: bool = False,
        prefer_west: bool = False,
        reserve_pad: bool = False,
    ) -> Dict[str, Any] | None:
        hit = _place_in_room(
            variant,
            yaws,
            room_box,
            blocked,
            catalog,
            prefer_front=prefer_front,
            prefer_west=prefer_west,
            reserve_fixture_pad=reserve_pad,
        )
        if hit is None and reserve_pad:
            hit = _place_in_room(
                variant,
                yaws,
                room_box,
                blocked,
                catalog,
                prefer_front=prefer_front,
                prefer_west=prefer_west,
                reserve_fixture_pad=False,
            )
        if hit is None:
            return None
        pos, yaw = hit
        obj = {
            "id": item_id,
            "variant": variant,
            "offsetCm": [int(round(pos[0])), int(round(pos[1])), 0],
            "yawDeg": yaw,
            "supportId": "Ground",
            "layer": "Primary",
        }
        env = _env(variant, pos, yaw, catalog)
        blocked.append(env)
        placed_env[item_id] = env
        items.append(obj)
        return obj

    def add_on_top(
        parent: Dict[str, Any],
        item_id: str,
        variant: str,
        dx: float,
        dy: float,
        layer: str,
        rel_yaw: int = 0,
    ) -> Dict[str, Any] | None:
        p_env = placed_env[parent["id"]]
        cw, cd, ch = catalog[variant]["spanCm"]
        final_yaw = (parent["yawDeg"] + rel_yaw) % 360
        ew, ed = (cd, cw) if final_yaw % 180 else (cw, cd)
        cx = max(p_env[0] + ew / 2.0 + 2.0, min(p_env[3] - ew / 2.0 - 2.0, parent["offsetCm"][0] + dx))
        cy = max(p_env[1] + ed / 2.0 + 2.0, min(p_env[4] - ed / 2.0 - 2.0, parent["offsetCm"][1] + dy))
        tz = top_z(parent["variant"])
        obj = {
            "id": item_id,
            "variant": variant,
            "offsetCm": [round(cx), round(cy), tz],
            "yawDeg": final_yaw,
            "supportId": parent["id"],
            "layer": layer,
        }
        env = bi.envelope(obj, catalog)
        if env[0] < p_env[0] + 1.0 or env[3] > p_env[3] - 1.0 or env[1] < p_env[1] + 1.0 or env[4] > p_env[4] - 1.0:
            return None
        if env[5] > room_box[5]:
            return None
        if any(_overlaps_box(env, prev) for prev in placed_env.values()):
            return None
        placed_env[item_id] = env
        items.append(obj)
        return obj

    is_gf = space["floor"] == 0
    if space["hasOpenFrontCounter"]:
        # Strictly preserve Counter & Shelves item IDs for assemble_shuangjin.py:1310 & ShelfLamp.
        counter = add_ground("Counter", main_var, (0, 90, 180, -90), prefer_front=True, reserve_pad=is_gf)
        if counter is None:
            counter = add_ground("Counter", "SM_Int_Furniture_05", (0, 90, 180, -90), prefer_front=True)
        add_ground("Shelves", shelf_var, (90, -90, 0, 180), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        bench = add_ground("WorkBench", work_var, (90, -90, 0, 180), prefer_front=False, prefer_west=True, reserve_pad=is_gf)
        add_ground("Seat", seat_var, (0, 90, 180, -90), prefer_front=True, prefer_west=False, reserve_pad=is_gf)
        if counter is not None:
            add_on_top(counter, "TradeWares", func_a, -22, 0, "Functional", 0)
            add_on_top(counter, "FrontSample", inc_a, 24, 4, "Incidental", inc_yaws[0])
        if bench is not None:
            add_on_top(bench, "WorkTools", func_b, -28, 0, "Functional", 0)
            add_on_top(bench, "WorkDetail", inc_b, 26, 6, "Incidental", inc_yaws[1])
            add_on_top(bench, "WorkNote", inc_c, 26, -18, "Incidental", inc_yaws[2])
        elif counter is not None:
            add_on_top(counter, "FrontDetail", inc_b, 2, -6, "Incidental", inc_yaws[1])
    else:
        table = add_ground("MainTable", main_var, (0, 90, 180, -90), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        if table is None:
            table = add_ground("MainTable", "SM_Int_Furniture_05", (0, 90, 180, -90), prefer_front=False)
        add_ground("Seat", seat_var, (0, 90, 180, -90), prefer_front=False, prefer_west=False, reserve_pad=is_gf)
        add_ground("Shelves", shelf_var, (90, -90, 0, 180), prefer_front=False, prefer_west=True, reserve_pad=is_gf)
        secondary = add_ground("SideStation", work_var, (90, -90, 0, 180), prefer_front=True, prefer_west=False, reserve_pad=is_gf)
        if table is not None:
            add_on_top(table, "StationTools", func_a, -36, 0, "Functional", 0)
            add_on_top(table, "ActivityA", inc_a, 28, 12, "Incidental", inc_yaws[0])
            add_on_top(table, "ActivityB", inc_b, 32, -16, "Incidental", inc_yaws[1])
        if secondary is not None:
            add_on_top(secondary, "SideTools", func_b, -24, 0, "Functional", 0)
            add_on_top(secondary, "SideTrace", inc_c, 26, 4, "Incidental", inc_yaws[2])
        elif table is not None:
            add_on_top(table, "ActivityC", inc_c, 0, -18, "Incidental", inc_yaws[2])

    return items


def build_room_specs(layout: Dict[str, Any], bounds_probe: Any = None) -> Dict[str, Any]:
    """Return explicit 3-layer interior recipes for all 24 SubZone_D rooms."""
    specs: Dict[str, Any] = {}
    for space in layout["Spaces"]:
        sid = space["id"]
        if sid not in _ROOM_RECIPES:
            continue
        specs[sid] = (
            lambda sp, lt, cat, _probe=bounds_probe: _compose_subzone_d_room(sp, lt, cat, _probe)
        )
    return specs


# ---------------------------------------------------------------------------
# SubZone_D Explicit Non-Modulo Stalls (24) & Editable Outdoor Scenes (12)
# Strictly excludes protected SCN_D2_26 and protected Bazaar stalls.
# ---------------------------------------------------------------------------
SUBZONE_D_STALLS: Dict[str, Dict[str, Any]] = {
    # Existing 21 HUB_D2_04 stalls (STL_D2_004..084 step 4) replaced with bespoke South Canal stories.
    "STL_D2_004": {
        "recipe": "RiverCrabBaskets S4 N6 G31",
    },
    "STL_D2_008": {
        "recipe": "LotusRootStand S8 G35 D9",
    },
    "STL_D2_012": {
        "recipe": "WaterChestnutBooth S12 G37 G3",
    },
    "STL_D2_016": {
        "recipe": "BokChoyCrates S16 G32 G9",
    },
    "STL_D2_020": {
        "recipe": "GingerScallionStand S20 G41 G15",
    },
    "STL_D2_024": {
        "recipe": "PickledRadishJars S24 G21 G38",
        "back_stock": "C12",
    },
    "STL_D2_028": {
        "recipe": "PersimmonTrayBooth S28 G43 G27",
    },
    "STL_D2_032": {
        "recipe": "BambooShootBaskets S32 G44 G33",
    },
    "STL_D2_036": {
        "recipe": "FreshwaterEelTubs S36 N10 D1",
        "back_stock": "G35",
    },
    "STL_D2_040": {
        "recipe": "SaltedDuckEggJars S4 G39 G47",
    },
    "STL_D2_044": {
        "recipe": "TaroAndYamBooth S8 G44 G10",
    },
    "STL_D2_048": {
        "recipe": "LoquatWickerStand S12 G31 G10",
    },
    "STL_D2_052": {
        "recipe": "BeanSproutTubs S16 G28 G10",
        "pitch": (-4480, 8350, 178),
        "ground_bearings": (327.25, 327.25, 327.25),
    },
    "STL_D2_056": {
        "recipe": "SesameCakeBooth S20 G38 G14",
    },
    "STL_D2_060": {
        "recipe": "FermentedSoyCrocks S24 G51 G28",
    },
    "STL_D2_064": {
        "recipe": "CanalGreensBooth S28 G32 G16",
    },
    "STL_D2_068": {
        "recipe": "DriedShrimpTrays S32 N14 G46",
    },
    "STL_D2_072": {
        "recipe": "RedDateBaskets S36 G47 G24",
        "back_stock": "G35",
    },
    "STL_D2_076": {
        "recipe": "SweetOsmanthusJars S4 G15 G52",
    },
    "STL_D2_080": {
        "recipe": "RoastedChestnutStand S8 G44 G20",
        "back_stock": "C12",
    },
    "STL_D2_084": {
        "recipe": "MulberryBasketBooth S12 G35 G18",
        "back_stock": "G35",
    },
    # 3 Additive Wave 2 SubZone_D stalls (STL_D2_096..098)
    "STL_D2_096": {
        "recipe": "LotusProduce S10 G37",
        "pitch": (-2890, 9075, 0),
        "place_settings": {
            "S10": (
                ("G31", -56, -12, -14),
                ("G35", 4, 14, 9),
                ("C12", 52, -14, -18),
                ("M4", 60, 18, 12),
            ),
        },
        "ground_bearings": (310.0, 314.0),
    },
    "STL_D2_097": {
        "recipe": "Hawker S21 G38",
    },
    "STL_D2_098": {
        "recipe": "MelonBaskets S28 G41 G43",
        "pitch": (4460, 9700, 270),
        "back_stock": "G5",
        "ground_bearings": (381.0, 381.0, 381.0),
    },
}

SUBZONE_D_SCENES: Dict[str, Dict[str, Any]] = {
    # 10 Editable South Canal North Bank scenes (SCN_D2_19..25, 27..29; SCN_D2_26 protected!)
    "SCN_D2_19": {
        "recipe": "StringPeppers S30 G54 F17 G5",
        "place_settings": {
            "S30": (
                ("G50", -50, 10, -7),
                ("G52", 34, -12, 11),
            ),
        },
    },
    "SCN_D2_20": {
        "recipe": "RackDriedHerbs S26 P26 A28",
        "place_settings": {
            "S26": (
                ("G55", -54, 10, -9),
                ("G49", 8, -12, 13),
                ("H4", 58, 12, -19),
                ("C5", 62, -18, 7),
            ),
        },
    },
    "SCN_D2_21": {
        "recipe": "OfferColdPlums S35 G41 G47 P27",
    },
    "SCN_D2_22": {
        "recipe": "FoldHemp D27 S14 F14",
        "place_settings": {
            "S14": (
                ("T18", -50, 12, -10),
                ("T2", 20, -14, 12),
                ("I8", 66, 18, -8),
            ),
        },
    },
    "SCN_D2_23": {
        "recipe": "GrindSpice A24 A26 D28",
        "place_settings": {
            "A26": (
                ("H5", -34, 14, -16),
                ("G43", 0, -10, 9),
                ("C9", 36, 16, -22),
            ),
        },
        "ground_bearings": (318.5, 319.5, 320.25),
    },
    "SCN_D2_24": {
        "recipe": "WashCeladon D13 A22 A16 P28",
        "place_settings": {
            "A22": (
                ("C20", -30, -10, 14),
                ("C22", 2, 12, -19),
                ("C24", 32, -8, 9),
            ),
        },
    },
    "SCN_D2_25": {
        "recipe": "PressTeaCakes S3 S10 F31",
        "place_settings": {
            "S10": (
                ("G38", -50, -8, -7),
                ("G39", 18, 12, 12),
                ("O12", 64, -14, -15),
            ),
        },
    },
    "SCN_D2_27": {
        "recipe": "CrateFruit F29 S2 D12",
        "place_settings": {
            "S2": (
                ("G31", -60, 14, -12),
                ("G32", 2, -12, 6),
                ("G35", 60, 16, -17),
            ),
        },
    },
    "SCN_D2_28": {
        "recipe": "StackRiceMeasures S28 G42 A12 G46",
    },
    "SCN_D2_29": {
        "recipe": "CheckWeaverInvoice D22 A30 F24",
        "place_settings": {
            "A30": (
                ("O14", -28, 14, -10),
                ("G24", -14, -12, 7),
                ("C3", 28, 12, -14),
            ),
        },
    },
    # 2 Additive Wave 2 SubZone_D hero storytelling scenes (SCN_D2_41..42)
    "SCN_D2_41": {
        "recipe": "PauseBargeHampers G36 N16 D9",
        "pitch": (-3340, 8220, 180),
        "ground_bearings": (285.0, 285.0, 285.0),
    },
    "SCN_D2_42": {
        "recipe": "MillSoybeanCurd D14 A18",
        "pitch": (4230, 11825, 90),
        "place_settings": {
            "A18": (
                ("C18", -32, 12, -15),
                ("M9", -24, -16, 12),
                ("G42", 20, 8, -7),
            ),
        },
        "ground_bearings": (437.5, 438.75),
    },
}

# Measured ground bearings for backStock items (reloaded SM_Street_D2_Connections + dual-diagonal H16).
SUBZONE_D_GROUND_BEARINGS: Dict[str, Any] = {
    "STL_D2_024_Stock": 440.75,
    "STL_D2_048_Stock": 424.25,
    "STL_D2_080_Stock": 425.75,
    "STL_D2_098_Stock": 381.0,
}


def build_stall_and_scene_specs(layout: Dict[str, Any], terrain_probe: Any = None) -> Dict[str, Any]:
    """Return explicit non-modulo stall, scene, and measured ground-bearing recipes for SubZone_D."""
    _ = (layout, terrain_probe)
    bearings: Dict[str, Any] = dict(SUBZONE_D_GROUND_BEARINGS)
    for group in (SUBZONE_D_STALLS, SUBZONE_D_SCENES):
        for item_id, spec in group.items():
            if "ground_bearings" in spec:
                bearings[item_id] = spec["ground_bearings"]
    return {
        "stalls": {k: dict(v) for k, v in SUBZONE_D_STALLS.items()},
        "scenes": {k: dict(v) for k, v in SUBZONE_D_SCENES.items()},
        "ground_bearings": bearings,
    }


def build_site_items(plan: Any) -> None:
    """Append SubZone_D lanterns, water-stair hampers, well-court vignette & broker-inn crates.

    Strictly never touches protected CONN_D2_022, BLD_D2_065_Front, BLD_D2_065, or SCN_D2_26.
    """
    # 1. Western Produce-Sorting Arcade (CONN_D2_067, SM_Conn_MarketArcade_03 read-only, dry=True):
    #    Four hanging lanterns seated flush against ARCH-004's upgraded SM_Conn_MarketArcade_03
    #    tie-beam soffits (y = +/-190.0 cm, z = 346.0 / 362.5 cm), plus covered
    #    produce-sorting rinsing tub & wicker hampers tucked strictly along the north colonnade edge.
    if "CONN_D2_067" in plan.rows:
        arc = plan.site_items(2, "ProduceArcade", "CONN_D2_067", "Conn_MarketArcade_03", dry=True)
        arc("Lamp_SW", "Light_StreetLantern_01", (-225.0, -190.0, 346.0))
        arc("Lamp_SE", "Light_StreetLantern_05", (225.0, -190.0, 362.5))
        arc("Lamp_NW", "Light_StreetLantern_05", (-225.0, 190.0, 362.5))
        arc("Lamp_NE", "Light_StreetLantern_01", (225.0, 190.0, 346.0))
        # Covered produce-sorting edge tucked cleanly in clear inter-column bays (local y=+242..+250,
        # strictly outside ARCH-004's |y|<=215 stone curb & columns and clear of |y|<154 walk aisle).
        plan.add(
            2, "ProduceArcade_RinseTub", "CONN_D2_067", "SM_Trade_Domestic_09",
            [-3054.0, 8700.0, 308.75], -12,
            support="Ground", layer="Functional", dry=True, connectors=("LNK_D2_SouthCanalNorthBank",),
        )
        plan.add(
            2, "ProduceArcade_LotusHamper", "CONN_D2_067", "SM_Trade_Goods_31",
            [-2980.0, 8692.0, 309.75], 16,
            support="Ground", layer="Functional", dry=True, connectors=("LNK_D2_SouthCanalNorthBank",),
        )
        plan.add(
            2, "ProduceArcade_GreensBasket", "CONN_D2_067", "SM_Trade_Goods_35",
            [-2715.0, 8692.0, 314.0], -9,
            support="Ground", layer="Functional", dry=True, connectors=("LNK_D2_SouthCanalNorthBank",),
        )
        plan.add(
            2, "ProduceArcade_BrineJar", "CONN_D2_067", "SM_Trade_Goods_09",
            [-2546.0, 8692.0, 316.5], 22,
            support="Ground", layer="Functional", dry=True, connectors=("LNK_D2_SouthCanalNorthBank",),
        )

    # 2. Dripping wicker barge hampers paused halfway up LNK_Port_WaterStair_02_01:
    #    Centered strictly inside exposed 25-cm treads south of the quay apron
    #    (x=212.5 z=152, x=237.5 z=136, x=262.5 z=120 — all above embankment & water!)
    #    along east cheek (y=92..94, preserving 204 cm >= 200 cm western stair travel),
    #    plus a dripping wicker greens basket on the flat Z=285.0 quay landing head.
    if "LNK_Port_WaterStair_02_01" in plan.rows:
        stair = plan.site_items(2, "WaterStair", "LNK_Port_WaterStair_02_01", "Port_WaterStair_02")
        stair("UpperHamper", "Trade_Goods_05", (212.5, 92.0, 152.0), 90)
        stair("MidHamper", "Trade_Goods_11", (237.5, 92.0, 136.0), 90)
        stair("CatchJar", "Trace_Ceramic_04", (262.5, 94.0, 120.0), -15)
        plan.add(
            2, "WaterStair_LandingBasket", "LNK_Port_WaterStair_02", "SM_Trade_Goods_35",
            [-3095.0, 8210.0, 285.0], 18,
            support="Ground", layer="Functional", connectors=("LNK_D2_SouthCanalNorthBank",),
        )

    # 3. South-Produce Courtyard Stone Well (CONN_D2_068, SM_Conn_CivicFocal_08 read-only)
    #    and Milling Court (BLD_D2_094):
    #    - Rinsed dipper, pitcher & cup on exact well rim z = 76.0 cm.
    #    - Granite soybean quern (Trade_Amenity_20), woven drying colanders (Goods_31/35),
    #      and warm courtyard lantern on flat Z=446 lane curb facing CONN_D2_068, plus
    #      stoneware soy-milk vat and rinsing vessel in the recessed well pocket.
    if "CONN_D2_068" in plan.rows:
        well = plan.site_items(2, "MillWell", "CONN_D2_068", "Conn_CivicFocal_08")
        well("RimDipper", "Trace_Ceramic_02", (0.0, -64.0, 76.0), -14)
        well("RimPitcher", "Trace_Ceramic_05", (0.0, 64.0, 76.0), 22)
        well("RimCup", "Trace_Ceramic_09", (-44.0, 44.0, 76.0), -19)
        plan.add(
            2, "MillCourt_SoybeanQuern", "CONN_D2_068", "SM_Trade_Amenity_20",
            [4065.0, 11260.0, 446.0], 14,
            support="Ground", layer="Functional", connectors=("LNK_D2_SouthProduceCrossLane",),
        )
        plan.add(
            2, "MillCourt_ColanderA", "CONN_D2_068", "SM_Trade_Goods_31",
            [4075.0, 11365.0, 446.0], 21,
            support="Ground", layer="Functional", connectors=("LNK_D2_SouthProduceCrossLane",),
        )
        plan.add(
            2, "MillCourt_ColanderB", "CONN_D2_068", "SM_Trade_Goods_35",
            [4075.0, 11435.0, 446.25], -16,
            support="Ground", layer="Functional", connectors=("LNK_D2_SouthProduceCrossLane",),
        )
        plan.add(
            2, "MillCourt_WellLantern", "CONN_D2_068", "SM_Light_InteriorLamp_03",
            [4075.0, 11175.0, 446.0], 0,
            support="Ground", layer="Fixture", connectors=("LNK_D2_SouthProduceCrossLane",),
        )
        plan.add(
            2, "MillCourt_SoyVat", "CONN_D2_068", "SM_Trade_Goods_09",
            [4300.0, 11210.0, 412.75], -11,
            support="Ground", layer="Functional", connectors=("LNK_D2_SouthProduceCrossLane",),
        )
        plan.add(
            2, "MillCourt_RinseBucket", "CONN_D2_068", "SM_Trace_Ceramic_12",
            [4270.0, 11410.0, 428.25], -18,
            support="Ground", layer="Incidental", connectors=("LNK_D2_SouthProduceCrossLane",),
        )

    # 4. East-Bank Produce-Broker Inn (BLD_D2_095) & Stone-Mill Workshop (BLD_D2_094) thresholds:
    #    Stacked winter melons & slatted citrus crate on flat Z=446 cross-lane curb facing
    #    BLD_D2_095 (>100 cm clear of west wall X=4200 & Door_01 sweep at Y=10300, preserving
    #    >= 260 cm travel lane), and steaming tofu-broth hearth outside BLD_D2_094 (M11 anchor).
    if "BLD_D2_094" in plan.rows:
        hearth = plan.add(
            2, "MillShop_SoyHearth", "BLD_D2_094", "SM_Light_HearthEmbers_03",
            [3715.0, 10910.0, 418.0], 90,
            support="Ground", layer="Fixture", connectors=("LNK_D2_SouthProduceCrossLane",),
        )
        if "M11" not in hearth["motionIds"]:
            hearth["motionIds"].append("M11")
        hearth["sourceId"] = hearth["id"]

    if "BLD_D2_095" in plan.rows:
        plan.add(
            2, "BrokerInn_MelonBasketA", "BLD_D2_095", "SM_Trade_Goods_41",
            [4075.0, 10465.0, 446.0], 17,
            support="Ground", layer="Functional", connectors=("LNK_D2_SouthProduceCrossLane",),
        )
        plan.add(
            2, "BrokerInn_MelonBasketB", "BLD_D2_095", "SM_Trade_Goods_43",
            [4075.0, 10525.0, 446.0], -23,
            support="Ground", layer="Functional", connectors=("LNK_D2_SouthProduceCrossLane",),
        )
        plan.add(
            2, "BrokerInn_CitrusCrate", "BLD_D2_095", "SM_Trade_Freight_26",
            [4065.0, 10135.0, 446.0], 90,
            support="Ground", layer="Functional", connectors=("LNK_D2_SouthProduceCrossLane",),
        )

    # 5. SubZone_D open-front commercial storefront lanterns (strictly skipping protected BLD_D2_065_Front!):
    #    Both SM_Storefront_ArcadeBay_01 and SM_Storefront_FoldedShutter_01 have exact lintel
    #    underside at (+/-133, 17, 311.0).
    storefront_lamps = (
        ("MillShop", "BLD_D2_094_Front", "Storefront_FoldedShutter_01", "Light_StreetLantern_05"),
        ("WestDockShop", "BLD_D2_061_Front", "Storefront_ArcadeBay_01", "Light_StreetLantern_01"),
        ("SpiceShop", "BLD_D2_062_Front", "Storefront_FoldedShutter_01", "Light_StreetLantern_05"),
        ("CeladonShop", "BLD_D2_063_Front", "Storefront_ArcadeBay_01", "Light_StreetLantern_01"),
        ("TeaPressShop", "BLD_D2_064_Front", "Storefront_FoldedShutter_01", "Light_StreetLantern_05"),
        ("OrchardShop", "BLD_D2_066_Front", "Storefront_FoldedShutter_01", "Light_StreetLantern_01"),
        ("GrainShop", "BLD_D2_068_Front", "Storefront_FoldedShutter_01", "Light_StreetLantern_05"),
    )
    for prefix, frame_id, variant_short, lamp in storefront_lamps:
        if frame_id in plan.rows:
            sf = plan.site_items(2, prefix, frame_id, variant_short, dry=True)
            sf("LampW", lamp, (-133.0, 17.0, 311.0))
            sf("LampE", lamp, (133.0, 17.0, 311.0))


def get_cycles_cameras() -> Dict[str, Dict[str, Any]]:
    """Return locked Cycles critique cameras for SubZone_D (C6 + detail, threshold, plan, 18:30, 23:00)."""
    return {
        "C6_SubZone_D": {
            "locationCm": (-2000.0, 7900.0, 718.0),
            "targetCm": (-600.0, 8800.0, 558.0),
            "lensMm": 24,
            "time": "11:00",
        },
        "C6_SubZone_D_Dusk": {
            "locationCm": (-2000.0, 7900.0, 718.0),
            "targetCm": (-600.0, 8800.0, 558.0),
            "lensMm": 24,
            "time": "18:30",
        },
        "C6_SubZone_D_Night": {
            "locationCm": (-2000.0, 7900.0, 718.0),
            "targetCm": (-600.0, 8800.0, 558.0),
            "lensMm": 24,
            "time": "23:00",
        },
        "D1_WaterStair_Detail": {
            "locationCm": (-3320.0, 7620.0, 345.0),
            "targetCm": (-3120.0, 8160.0, 215.0),
            "lensMm": 28,
            "time": "11:00",
        },
        "D2_ArcadeThreshold": {
            "locationCm": (-3440.0, 8450.0, 465.0),
            "targetCm": (-2620.0, 8540.0, 415.0),
            "lensMm": 28,
            "time": "11:00",
        },
        "D3_WellCourt_Detail": {
            "locationCm": (3890.0, 11020.0, 610.0),
            "targetCm": (4310.0, 11420.0, 500.0),
            "lensMm": 28,
            "time": "11:00",
        },
        "D4_BrokerInn_Detail": {
            "locationCm": (3780.0, 10020.0, 585.0),
            "targetCm": (4260.0, 10340.0, 485.0),
            "lensMm": 26,
            "time": "11:00",
        },
        "D5_WellCourt_Night": {
            "locationCm": (3860.0, 10940.0, 615.0),
            "targetCm": (4280.0, 11400.0, 505.0),
            "lensMm": 28,
            "time": "23:00",
        },
        "P1_SubZoneD_Plan": {
            "locationCm": (600.0, 9600.0, 5600.0),
            "targetCm": (600.0, 9400.0, 350.0),
            "lensMm": 26,
            "time": "11:00",
        },
    }
