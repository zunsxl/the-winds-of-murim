"""Z4_EastGuildQuarter — Eastern Notary/Archive Lanes & Retaining Terrace (DEC-153).

Owns 11 modular lots (BLD_D3_018..020, 047..049 and 059..063),
4 stalls (STL_D3_024..026, 032), and 6 scenes (SCN_D3_24..27, 35, 36).
Wave 4 Micro-Detail refines 0.5-3 m hand-scale material response (cloth, paper,
wicker, timber, carved celadon soapstone, open cinnabar wax bowls, hemp cordage,
bronze hardware), asymmetric hand-set work traces, storefront intake ledges, and
authentic terracotta/bamboo/cedar terrace drain repair stock (0 identical rigid boxes).
Wave 5 Weathering (ARCH-016) channels eastern escarpment moisture runoff cleanly into
curb gutters below CONN_D3_107/108/112 while keeping recessed shop joinery crisp and dry,
replaces pale/plaster-mismatched interior wear with authentic dark-timber wax-groove and
rubbed-polish patina beside swept entry stones on all 6 Z4 thresholds, verifies BLD_D3_049
darker replacement roof tiles & lighter cedar trim/slats, and confirms balanced Day/Dusk/Night
lantern lighting (0 daylight orange wash, 0 blanket grime).
Dimensions in cm, placement in support space.
"""

from __future__ import annotations

import math

SUBZONE_ID = "east_quarter"
OWNED_CONNECTIVES = ()
OWNED_LANDMARKS = ()

Z4_LOTS = (
    "BLD_D3_018",
    "BLD_D3_019",
    "BLD_D3_020",
    "BLD_D3_047",
    "BLD_D3_048",
    "BLD_D3_049",
)


def build_meshes(ctx):
    return False


def _ground(rooms, catalog, item_id, code, xy, yaw, layer="Primary"):
    variant = rooms.model(code)
    obj = rooms.item(item_id, variant, (xy[0], xy[1], 0), yaw, layer)
    if code.startswith(("F", "R")):
        obj["topCm"] = catalog[variant]["spanCm"][2]
    return obj


def _on_top(rooms, sj, parent, item_id, code, xy, layer="Incidental", rel_yaw=0):
    variant = rooms.model(code)
    yaw = parent["yawDeg"]
    pos = sj.transform_cm((xy[0], xy[1], parent["topCm"]), parent["offsetCm"], yaw)
    return rooms.item(
        item_id,
        variant,
        [round(pos[0]), round(pos[1]), parent["topCm"]],
        yaw + rel_yaw,
        layer,
        parent["id"],
    )


def _assay_018(rooms, sj, space, catalog):
    if space["floor"] == 0:
        # Silver & metal assayer: brass balance scale, slate touchstone/inkstone block
        # with brass dropper, 4-clasp weight case, open cinnabar flux/wax dish,
        # stylus rest, open assay ledger, silver ingot dish, rear lockbox & guild register.
        f0 = _ground(rooms, catalog, "F0", "F25", (196, -70), -90)
        f1 = _ground(rooms, catalog, "F1", "F26", (138, 46), 0)
        f3 = _ground(rooms, catalog, "F3", "F4", (210, 155), -90)
        f4 = _ground(rooms, catalog, "F4", "F35", (214, 296), -90)
        chest = _ground(rooms, catalog, "VaultChest", "F27", (-188, 240), 90)
        return [
            f0, f1, f3, f4, chest,
            _on_top(rooms, sj, f0, "Scale", "D28", (18, 22), "Functional"),
            _on_top(rooms, sj, f0, "TouchstoneSet", "D23", (-42, 16), "Functional"),
            _on_top(rooms, sj, f0, "AssayLedger", "B7", (-44, -18), rel_yaw=-6),
            _on_top(rooms, sj, f0, "WeightCase", "P9", (2, -19), rel_yaw=9),
            _on_top(rooms, sj, f0, "IngotDish", "C11", (46, -18), rel_yaw=-11),
            _on_top(rooms, sj, f0, "FluxBowl", "C17", (62, 10), rel_yaw=14),
            _on_top(rooms, sj, f4, "Strongbox", "D30", (-28, 0), "Functional"),
            _on_top(rooms, sj, f4, "AssayLamp", "D1", (32, 0), "Functional"),
            _on_top(rooms, sj, chest, "IngotBox", "D36", (-52, 0), "Functional"),
            _on_top(rooms, sj, chest, "GuildAssayVol", "B16", (48, 12), rel_yaw=-8),
            _on_top(rooms, sj, chest, "AssayTwine", "P11", (56, -16), rel_yaw=16),
            _ground(rooms, catalog, "FloorWear", "W6", (134, 150), 0, "Incidental"),
        ]
    f0 = _ground(rooms, catalog, "F0", "F31", (196, -70), -90)
    f1 = _ground(rooms, catalog, "F1", "F32", (136, 44), 0)
    f2 = _ground(rooms, catalog, "F2", "F33", (188, -252), -90)
    f3 = _ground(rooms, catalog, "F3", "F34", (210, 290), -90)
    return [
        f0, f1, f2, f3,
        _on_top(rooms, sj, f0, "AssayAbacus", "D29", (12, 16), "Functional"),
        _on_top(rooms, sj, f0, "LogBook", "B4", (-46, -18), rel_yaw=8),
        _on_top(rooms, sj, f0, "CordSpool", "P11", (54, -16), rel_yaw=-14),
        _on_top(rooms, sj, f0, "SealBox", "P1", (-46, 16), rel_yaw=-7),
        _on_top(rooms, sj, f0, "WorkWear", "W8", (4, -20)),
        _on_top(rooms, sj, f2, "SampleBox", "D36", (-54, 0), "Functional"),
        _on_top(rooms, sj, f2, "ClothWrap", "T4", (54, 0)),
        _ground(rooms, catalog, "Stock", "D31", (134, 296), 0, "Functional"),
    ]


def _notary_019(rooms, sj, space, catalog):
    if space["floor"] == 0:
        # Maritime contract notary: twin angled silk/freight contract scrolls (B22/B18),
        # carved celadon soapstone seal (M1), 3-clasp leather+wicker seal case (P5),
        # open warm cinnabar wax dish (C17) + sealing styluses (C22), inkstone+brushes (D23),
        # guild deed register (B16), scroll pigeonholes, and rear charter chest.
        f0 = _ground(rooms, catalog, "F0", "F37", (204, -76), -90)
        f1 = _ground(rooms, catalog, "F1", "F38", (136, 48), 0)
        f3 = _ground(rooms, catalog, "F3", "F40", (218, 152), -90)
        f4 = _ground(rooms, catalog, "F4", "F41", (222, 298), -90)
        chest = _ground(rooms, catalog, "CharterChest", "F39", (-198, 248), 90)
        return [
            f0, f1, f3, f4, chest,
            _on_top(rooms, sj, f0, "ContractA", "B22", (-48, 26), rel_yaw=-10),
            _on_top(rooms, sj, f0, "ContractB", "B18", (-44, 7), rel_yaw=7),
            _on_top(rooms, sj, f0, "SoapstoneSeal", "M1", (0, 26), rel_yaw=16),
            _on_top(rooms, sj, f0, "SealBox", "P5", (24, 24), rel_yaw=-9),
            _on_top(rooms, sj, f0, "WaxDish", "C17", (52, 22), rel_yaw=12),
            _on_top(rooms, sj, f0, "WaxStylus", "C22", (46, 2), rel_yaw=-8),
            _on_top(rooms, sj, f0, "InkBlotter", "D23", (-36, -20), "Functional"),
            _on_top(rooms, sj, f0, "DeedRegister", "B16", (22, -20), rel_yaw=6),
            _on_top(rooms, sj, f0, "WaxGroove", "W4", (54, -20)),
            _on_top(rooms, sj, f4, "ScrollRack", "D22", (-20, 0), "Functional"),
            _on_top(rooms, sj, f4, "NotaryLamp", "D1", (38, 0), "Functional"),
            _on_top(rooms, sj, chest, "SealChest", "D42", (-52, 0), "Functional"),
            _on_top(rooms, sj, chest, "BoundDeeds", "B17", (24, 10), rel_yaw=-7),
            _on_top(rooms, sj, chest, "HempSpool", "P19", (71, -14), rel_yaw=14),
            _ground(rooms, catalog, "FloorWear", "W14", (136, 152), 0, "Incidental"),
        ]
    f0 = _ground(rooms, catalog, "F0", "F19", (204, -76), -90)
    f1 = _ground(rooms, catalog, "F1", "F20", (136, 42), 0)
    f3 = _ground(rooms, catalog, "F3", "F22", (218, -264), -90)
    f4 = _ground(rooms, catalog, "F4", "F23", (222, 292), -90)
    return [
        f0, f1, f3, f4,
        _on_top(rooms, sj, f0, "DraftInk", "D23", (-36, 16), "Functional"),
        _on_top(rooms, sj, f0, "DraftCharter", "B15", (36, 14), rel_yaw=-5),
        _on_top(rooms, sj, f0, "BrushRest", "P14", (-36, -20), rel_yaw=8),
        _on_top(rooms, sj, f0, "DeskWear", "W28", (34, -18)),
        _on_top(rooms, sj, f4, "ScrollHold", "D22", (-18, 0), "Functional"),
        _on_top(rooms, sj, f4, "TeaCup", "C1", (42, 0)),
        _ground(rooms, catalog, "Stock", "D37", (142, 296), 0, "Functional"),
    ]


def _notary_020(rooms, sj, space, catalog):
    if space["floor"] == 0:
        # Prosperous wide notary chamber: twin angled charter scrolls (B14/B22),
        # carved soapstone seal (M4), stitched leather 4-clasp seal case (P21),
        # open cinnabar clay wax pot (C24) & shallow stamp dish (C17), inkstone+brushes (D23),
        # 4-brush leather rest (P18), witness seat, bound-ledger & scroll cabinets, rear vault.
        f0 = _ground(rooms, catalog, "F0", "F19", (256, -12), -90)
        f1 = _ground(rooms, catalog, "F1", "F20", (156, -12), 90)
        witness = _ground(rooms, catalog, "WitnessSeat", "F2", (356, -12), -90)
        f3 = _ground(rooms, catalog, "F3", "F22", (388, 155), -90)
        f4 = _ground(rooms, catalog, "F4", "F41", (216, 282), 0)
        f5 = _ground(rooms, catalog, "F5", "F24", (348, 284), 0)
        west_chest = _ground(rooms, catalog, "CharterChest", "F39", (-210, 256), 0)
        west_shelf = _ground(rooms, catalog, "WestShelf", "F40", (-386, 238), 90)
        return [
            f0, f1, witness, f3, f4, f5, west_chest, west_shelf,
            _on_top(rooms, sj, f0, "ContractA", "B14", (-46, 26), rel_yaw=-11),
            _on_top(rooms, sj, f0, "ContractB", "B22", (-42, 8), rel_yaw=8),
            _on_top(rooms, sj, f0, "SoapstoneSeal", "M4", (-2, 24), rel_yaw=14),
            _on_top(rooms, sj, f0, "SealCase", "P21", (24, 24), rel_yaw=-9),
            _on_top(rooms, sj, f0, "WaxPot", "C24", (54, 22), rel_yaw=11),
            _on_top(rooms, sj, f0, "WaxDish", "C17", (54, -2), rel_yaw=-14),
            _on_top(rooms, sj, f0, "InkBlotter", "D23", (-36, -20), "Functional"),
            _on_top(rooms, sj, f0, "OpenCharter", "B15", (24, -20), rel_yaw=5),
            _on_top(rooms, sj, f4, "ScrollRack", "D22", (-20, 0), "Functional"),
            _on_top(rooms, sj, f4, "DeskLamp", "D1", (38, 0), "Functional"),
            _on_top(rooms, sj, west_chest, "CharterBox", "D42", (-52, 0), "Functional"),
            _on_top(rooms, sj, west_chest, "BoundCompact", "B4", (48, 12), rel_yaw=-8),
            _on_top(rooms, sj, west_chest, "BrushRoll", "P18", (50, -18), rel_yaw=7),
            _ground(rooms, catalog, "FloorWear", "W19", (156, 130), 0, "Incidental"),
        ]
    f0 = _ground(rooms, catalog, "F0", "F37", (290, -40), -90)
    f1 = _ground(rooms, catalog, "F1", "F8", (196, -40), 90)
    f3 = _ground(rooms, catalog, "F3", "F16", (388, -50), -90)
    f5 = _ground(rooms, catalog, "F5", "F12", (335, 282), 0)
    return [
        f0, f1, f3, f5,
        _on_top(rooms, sj, f0, "TeaTray", "D17", (-36, 12), "Functional"),
        _on_top(rooms, sj, f0, "SupperBowl", "E6", (36, 10)),
        _on_top(rooms, sj, f0, "CupA", "C9", (-36, -20)),
        _on_top(rooms, sj, f0, "CupB", "C17", (36, -20)),
        _ground(rooms, catalog, "Stock", "D37", (220, 260), 0, "Functional"),
        _ground(rooms, catalog, "FloorWear", "W30", (200, -160), 0, "Incidental"),
    ]


def _annex_047(rooms, sj, space, catalog):
    if space["floor"] == 0:
        # A signed receipt on the work surface, a hanging brush rack to the
        # clerk's right, and sorted bundles for collection behind the abacus.
        f0 = _ground(rooms, catalog, "F0", "F37", (212, -55), -90)
        f1 = _ground(rooms, catalog, "F1", "F38", (138, -55), 90)
        f3 = _ground(rooms, catalog, "F3", "F40", (316, -55), -90)
        ledger_cab = _ground(rooms, catalog, "LedgerCab", "F22", (318, 125), -90)
        f4 = _ground(rooms, catalog, "F4", "F41", (195, 217), 0)
        chest = _ground(rooms, catalog, "ArchiveChest", "F39", (-237, 280), 0)
        returns = _ground(rooms, catalog, "DocketReturn", "R6", (204, 315), 0)
        return [
            f0, f1, f3, ledger_cab, f4, chest, returns,
            _ground(rooms, catalog, "ClerkMat", "W35", (0, 16), 0, "Incidental"),
            _on_top(rooms, sj, f0, "BrassLamp", "D1", (-54, 20), "Functional"),
            _on_top(rooms, sj, f0, "RegistrarSeal", "R2", (-46, -17), "Functional"),
            _on_top(rooms, sj, f0, "BrushStand", "R7", (55, 19), "Functional"),
            _on_top(rooms, sj, f0, "WaterDropper", "M1", (-25, 20), rel_yaw=15),
            _on_top(rooms, sj, f0, "RinseBowl", "C17", (-8, 29), rel_yaw=-12),
            _on_top(rooms, sj, f0, "BoundLedger", "B16", (18, 29), rel_yaw=7),
            _on_top(rooms, sj, f0, "OpenManifest", "B19", (9, -22), rel_yaw=-4),
            _on_top(rooms, sj, f0, "ShipDocket", "B4", (56, -24), rel_yaw=-11),
            _on_top(rooms, sj, f0, "DeskPolish", "W28", (7, 6)),
            _on_top(rooms, sj, chest, "ToolRoll", "P14", (-9, -23), rel_yaw=9),
            _on_top(rooms, sj, f4, "Abacus", "D29", (-28, 0), "Functional"),
            _on_top(rooms, sj, f4, "TallyBox", "D30", (26, 0), "Functional"),
            _on_top(rooms, sj, f4, "ClerkCup", "C1", (52, -8)),
            _on_top(rooms, sj, chest, "AnnexLockbox", "D42", (-54, 0), "Functional"),
            _on_top(rooms, sj, chest, "FiledDockets", "B21", (24, 12), rel_yaw=-6),
            _on_top(rooms, sj, chest, "ArchiveTwine", "P11", (71, -14), rel_yaw=18),
            _ground(rooms, catalog, "Stock", "D25", (312, 260), 0, "Functional"),
            _ground(rooms, catalog, "FloorWear", "W21", (150, 140), 0, "Incidental"),
        ]
    if space["floor"] == 1:
        f0 = _ground(rooms, catalog, "F0", "F19", (226, -60), -90)
        f1 = _ground(rooms, catalog, "F1", "F14", (142, -60), 90)
        f3 = _ground(rooms, catalog, "F3", "F16", (316, -60), -90)
        f5 = _ground(rooms, catalog, "F5", "F18", (250, 314), 0)
        return [
            f0, f1, f3, f5,
            _on_top(rooms, sj, f0, "TeaService", "D17", (-36, 12), "Functional"),
            _on_top(rooms, sj, f0, "ReviewLedger", "B11", (36, 12), rel_yaw=-6),
            _on_top(rooms, sj, f0, "CupA", "C9", (-36, -20)),
            _on_top(rooms, sj, f0, "CupB", "C25", (36, -20)),
            _ground(rooms, catalog, "Stock", "D37", (148, 290), 0, "Functional"),
        ]
    f0 = _ground(rooms, catalog, "F0", "F25", (222, -60), -90)
    f1 = _ground(rooms, catalog, "F1", "F26", (142, -60), 90)
    f2 = _ground(rooms, catalog, "F2", "F39", (296, 175), -90)
    f3 = _ground(rooms, catalog, "F3", "F28", (316, -60), -90)
    return [
        f0, f1, f2, f3,
        _on_top(rooms, sj, f0, "TallyBasket", "D26", (-36, 10), "Functional"),
        _on_top(rooms, sj, f0, "AuditRegister", "B23", (36, 10), rel_yaw=5),
        _on_top(rooms, sj, f0, "Twine", "P11", (36, -20), rel_yaw=-14),
        _on_top(rooms, sj, f2, "CrateA", "D30", (-52, 0), "Functional"),
        _on_top(rooms, sj, f2, "CrateB", "D37", (52, 0), "Functional"),
        _ground(rooms, catalog, "Stock", "D31", (160, 290), 0, "Functional"),
    ]


def _broker_048(rooms, sj, space, lot, catalog):
    if space["floor"] == 0:
        # A broker compares swatches against a tied cargo sample. A visitor can
        # follow the counter to the balance without crossing the stair landing.
        counter = _ground(rooms, catalog, "Counter", "R4", (222, -228), 0)
        ret = _ground(rooms, catalog, "Return", "F23", (388, -145), -90)
        desk = _ground(rooms, catalog, "BrokerDesk", "F25", (264, 30), -90)
        st0 = _ground(rooms, catalog, "Stool0", "F26", (164, -10), 90)
        st1 = _ground(rooms, catalog, "Stool1", "F26", (164, 72), 90)
        shelves = _ground(rooms, catalog, "Shelves", "F28", (386, 120), -90)
        steelyard = _ground(rooms, catalog, "FreightScale", "R8", (215, 267), 0)
        bench = _ground(rooms, catalog, "WorkBench", "F31", (-225, 260), 0)
        samples = _ground(rooms, catalog, "PieceGoods", "R5", (-157, -35), 90)
        sideboard = _ground(rooms, catalog, "CharterPress", "F50", (-361, 257), 0)
        items = [
            counter, ret, desk, st0, st1, shelves, steelyard, bench, samples, sideboard,
            _ground(rooms, catalog, "SampleMat", "W34", (-8, -16), 0, "Incidental"),
            _on_top(rooms, sj, counter, "Abacus", "D29", (-60, -6), "Functional"),
            _on_top(rooms, sj, counter, "Manifest", "B11", (2, -10)),
            _on_top(rooms, sj, counter, "ShipDocket", "B4", (4, 18)),
            _on_top(rooms, sj, counter, "SampleBowlA", "C1", (-84, 23)),
            _on_top(rooms, sj, counter, "SampleBowlB", "C17", (-63, 24), rel_yaw=-12),
            _on_top(rooms, sj, counter, "ContractBrushes", "R7", (60, 7), "Functional"),
            _on_top(rooms, sj, ret, "RinsePan", "D23", (-26, 0), "Functional"),
            _on_top(rooms, sj, ret, "SamplePlate", "C3", (22, 4), rel_yaw=6),
            _on_top(rooms, sj, ret, "SealWeight", "P1", (47, -6), rel_yaw=-10),
            _on_top(rooms, sj, desk, "CargoScale", "D28", (0, 22), "Functional"),
            _on_top(rooms, sj, desk, "FreightBook", "B19", (-44, -14), rel_yaw=6),
            _on_top(rooms, sj, desk, "BrushRest", "P14", (22, -18), rel_yaw=-8),
            _on_top(rooms, sj, desk, "BrokerSealBox", "P5", (54, -14), rel_yaw=11),
            _on_top(rooms, sj, desk, "WaxBowl", "C17", (-44, 18), rel_yaw=-15),
            _on_top(rooms, sj, desk, "DeskTrace", "W8", (56, 16)),
            _on_top(rooms, sj, bench, "ParcelBasket", "D26", (-38, 0), "Functional"),
            _on_top(rooms, sj, bench, "StrappedPack", "T4", (34, 8), rel_yaw=0),
            _on_top(rooms, sj, bench, "TwineSpool", "P11", (64, -22), rel_yaw=14),
            _on_top(rooms, sj, bench, "DeskWear", "W28", (14, -26)),
            _ground(rooms, catalog, "SampleJar", "D25", (358, 260), 0, "Functional"),
            _on_top(rooms, sj, sideboard, "SampleCrate", "D30", (-24, 0), "Functional"),
            _on_top(rooms, sj, sideboard, "PaperBundle", "B21", (26, -6), rel_yaw=7),
            _ground(rooms, catalog, "FloorWear", "W7", (164, -140), 0, "Incidental"),
        ]
        rooms.trade_lamp(lot, items)
        return items
    f0 = _ground(rooms, catalog, "F0", "F19", (280, -45), -90)
    f1 = _ground(rooms, catalog, "F1", "F20", (184, -45), 90)
    f2 = _ground(rooms, catalog, "F2", "F3", (280, 252), 0)
    f3 = _ground(rooms, catalog, "F3", "F4", (386, -45), -90)
    return [
        f0, f1, f2, f3,
        _on_top(rooms, sj, f0, "StudyLamp", "D1", (-44, 16), "Functional"),
        _on_top(rooms, sj, f0, "AccountBook", "B7", (24, 10), rel_yaw=-6),
        _on_top(rooms, sj, f0, "NightCup", "C1", (42, -20)),
        _ground(rooms, catalog, "Stock", "D25", (150, 260), 0, "Functional"),
        _ground(rooms, catalog, "FloorWear", "W21", (168, 20), 0, "Incidental"),
    ]


def _notary_courier_049(rooms, sj, space, lot, catalog):
    if space["floor"] == 0:
        # The stair and its rail end at local x=-40.5. Keep a continuous
        # 2 m passage east of them, plus a clear return to the first tread.
        # A shallow counter leads to a long locked case for folded packets.
        counter = _ground(rooms, catalog, "Counter", "R1", (204, -240), -90)
        shelves = _ground(rooms, catalog, "Shelves", "F40", (208, -86), -90)
        chest = _ground(rooms, catalog, "DispatchChest", "R9", (204, 68), -90)
        rail = _ground(rooms, catalog, "RailConsole", "F41", (212, 219), -90)
        press = _ground(rooms, catalog, "DispatchPress", "R3", (170, 324), 0)
        bench = _ground(rooms, catalog, "WorkBench", "F35", (-171, 344), 0)
        items = [
            counter, shelves, chest, rail, press, bench,
            _ground(rooms, catalog, "Runner", "W33", (66, -3), 0, "Incidental"),
            _on_top(rooms, sj, counter, "SoapstoneSeal", "R2", (5, -11), "Functional"),
            _on_top(rooms, sj, counter, "BrushStand", "R7", (-59, 12), "Functional"),
            _on_top(rooms, sj, counter, "ContractA", "B22", (55, -13), rel_yaw=-9),
            _on_top(rooms, sj, counter, "ContractB", "B18", (54, 10), rel_yaw=7),
            _on_top(rooms, sj, counter, "WaterDropper", "M1", (17, 21), rel_yaw=16),
            _on_top(rooms, sj, counter, "RinseBowl", "C17", (0, 21), rel_yaw=-14),
            _on_top(rooms, sj, counter, "StylusPair", "C22", (52, -28)),
            _on_top(rooms, sj, counter, "TwineSpool", "P11", (-22, 21), rel_yaw=-20),
            _on_top(rooms, sj, counter, "BrushRoll", "P18", (50, 26)),
            _on_top(rooms, sj, counter, "CounterWaxGroove", "W4", (-54, -19)),
            _on_top(rooms, sj, chest, "LatchLockbox", "D42", (-53, 15), "Functional"),
            _on_top(rooms, sj, chest, "CharterLedger", "B16", (-18, 19), rel_yaw=9),
            _on_top(rooms, sj, chest, "ChestWear", "W28", (-54, -16)),
            _on_top(rooms, sj, chest, "SealCase", "P9", (9, 20), rel_yaw=-12),
            _on_top(rooms, sj, chest, "ArchiveSatchel", "T4", (-10, -11)),
            _on_top(rooms, sj, chest, "CourierBundle", "T20", (54, 10)),
            _on_top(rooms, sj, chest, "WaxShavings", "W4", (43, -20)),
            _on_top(rooms, sj, rail, "DispatchPan", "D23", (-32, 0), "Functional"),
            _on_top(rooms, sj, rail, "DeedBook", "B4", (10, 10), rel_yaw=11),
            _on_top(rooms, sj, rail, "BenchTwine", "P19", (10, -10), rel_yaw=7),
            _on_top(rooms, sj, rail, "WaxCandle", "D45", (42, 0), "Functional"),
            _on_top(rooms, sj, bench, "ParcelAbacus", "D29", (28, 0), "Functional"),
            _on_top(rooms, sj, bench, "OilPaperPack", "T12", (-29, 0), rel_yaw=6),
            _ground(rooms, catalog, "FloorWear", "W14", (146, -283), 0, "Incidental"),
        ]
        items.append(rooms.item("TradeLamp", "SM_Light_StreetLantern_05", (199, 12, 344), 0, "Fixture"))
        return items
    f0 = _ground(rooms, catalog, "F0", "F25", (196, -70), -90)
    f1 = _ground(rooms, catalog, "F1", "F14", (134, 44), 0)
    f2 = _ground(rooms, catalog, "F2", "F9", (188, -252), -90)
    f5 = _ground(rooms, catalog, "F5", "F42", (212, 286), -90)
    return [
        f0, f1, f2, f5,
        _on_top(rooms, sj, f0, "SupperTray", "D17", (-36, 12), "Functional"),
        _on_top(rooms, sj, f0, "RouteChart", "B19", (36, 10), rel_yaw=-6),
        _on_top(rooms, sj, f0, "BowlA", "C9", (-36, -20)),
        _on_top(rooms, sj, f0, "BowlB", "E6", (36, -20)),
        _on_top(rooms, sj, f2, "RationBox", "D11", (-50, 0), "Functional"),
        _on_top(rooms, sj, f2, "TeaJar", "C2", (50, 0)),
        _ground(rooms, catalog, "Stock", "D37", (138, 290), 0, "Functional"),
    ]


def _east_room(space, lot, catalog):
    import build_shuangjin_interiors as rooms
    import shuangjin_common as sj

    bid = lot["id"]
    if bid == "BLD_D3_018":
        return _assay_018(rooms, sj, space, catalog)
    if bid == "BLD_D3_019":
        return _notary_019(rooms, sj, space, catalog)
    if bid == "BLD_D3_020":
        return _notary_020(rooms, sj, space, catalog)
    if bid == "BLD_D3_047":
        return _annex_047(rooms, sj, space, catalog)
    if bid == "BLD_D3_048":
        return _broker_048(rooms, sj, space, lot, catalog)
    if bid == "BLD_D3_049":
        return _notary_courier_049(rooms, sj, space, lot, catalog)
    raise ValueError(f"Unowned Z4 lot {bid}")


def build_room_specs(layout, bounds_probe=None):
    from . import rim_rooms

    specs = {s["id"]: _east_room for s in layout["Spaces"] if s["buildingId"] in Z4_LOTS}
    specs.update(rim_rooms.room_specs(layout))
    return specs


_STALLS = {
    24: {
        "recipe": "NestPorcelainInStraw S10 G23",
        "back_stock": "F16",
        "place_settings": {
            "S10": (("G52", -51, 3, 6), ("C1", 4, 16, 0), ("C17", -3, -16, 17), ("G49", 52, -12, -8)),
        },
    },
    25: {
        "recipe": "MeasureCaravanSpice S11 G42 G25",
        "back_stock": "A5",
        "place_settings": {
            "A5": (("G5", -44, 6, -7), ("H4", 2, -6, 11), ("O8", 42, 4, -9)),
        },
    },
    26: {
        "recipe": "CarveJadeSeals S36 G43 G26",
        "back_stock": "A10",
        "place_settings": {
            "A10": (("O4", -30, 10, -8), ("I9", 2, -12, 12), ("I14", 32, 8, -6), ("C17", -24, -15, 0)),
        },
    },
    32: {
        # Open guild ledger on board + woven archive hamper + handled wicker tally tray behind STL_D3_032.
        "recipe": "StampNotaryArchiveSeals S35 G4 G35",
        "back_stock": "G23",
    },
}

_SCENES = {
    24: {
        "recipe": "D3GradeSilkTariffBolts G17 A10 D5",
        "place_settings": {
            "A10": (("C10", -32, -12, 6), ("O15", -2, 11, -9), ("I12", 32, -10, 11)),
        },
    },
    25: {
        "recipe": "D3LogEastRimManifest F19 A13 F20",
        "place_settings": {
            "A13": (("O16", -50, 5, 7), ("I9", -25, -8, 6), ("G18", 8, 0, 0), ("O22", 51, 2, -13)),
        },
    },
    26: {
        "recipe": "D3SteepRimCourierTea P11 A14 P12",
        "place_settings": {
            "A14": (("C10", -32, 10, 5), ("I5", 2, -10, -8), ("H1", 34, 12, 0), ("O4", 30, -14, 11)),
        },
    },
    27: {
        "recipe": "D3AirGuildClerkSashes D6 A17 D7 P13",
        "place_settings": {
            "A17": (("T4", -44, 0, -6), ("I14", 6, -10, 8), ("O16", 46, 6, -11)),
        },
    },
    35: {
        # Seated on dead-flat 729 cm apron immediately beside BLD_D3_047 CustomsAnnex.
        "pitch": (11480, -19920, 90),
        "recipe": "D3ArchiveCustomsAnnexBoxes F22 A5 F14",
        "place_settings": {
            "A5": (("O16", -42, 6, -7), ("O22", 2, -6, 9), ("I14", 34, 6, -11), ("C17", 56, -8, 12)),
        },
    },
    36: {
        # Seated on ARCH-003 cut stone bed (836.0 cm) for East Terrace shutter & drain-tile joinery.
        "recipe": "D3JoinEastTerraceShutters F15 A6 D8",
        "place_settings": {
            "A6": (("O22", -22, 12, -8), ("I14", 8, -12, 11), ("I11", 30, 10, -7), ("C17", -28, -12, 14)),
        },
    },
}


def build_stall_and_scene_specs(layout, terrain_probe=None):
    """Z4_EastGuildQuarter stall and outdoor scene recipes (4 stalls, 6 scenes)."""
    stalls = {f"STL_D3_{n:03}": dict(spec) for n, spec in _STALLS.items()}
    scenes = {f"SCN_D3_{n:02}": dict(spec) for n, spec in _SCENES.items()}
    ground_bearings = {
        "STL_D3_032_Stock": 731.4,
        "SCN_D3_35": 729,
    }
    return {"stalls": stalls, "scenes": scenes, "ground_bearings": ground_bearings}


def build_site_items(plan):
    """Retaining-terrace drain repair tiles & hillside curb-gutter moisture runoff traces
    below CONN_D3_107/108/112, swept entry stones on all 6 Z4 thresholds contrasting with
    isolated curb-gutter moss (0 blanket grime), and dry BLD_D3_049/048 storefront joinery.
    """
    if "CONN_D3_112" in plan.rows:
        # Southern retaining-terrace catch-basin, silt bucket, foreground terracotta clay
        # repair tiles (Goods_42/40), bamboo drain conduits (Goods_48), cedar shoring slats
        # (Goods_36), woven mason's hamper (Goods_31), and channeled hillside moisture runoff
        # moss/silt strictly along the curb gutter & retaining toe (Trace_Wear_10/24).
        t112 = plan.site_items(3, "EastTerrace112", "CONN_D3_112", "Conn_MasonryRetain_12", "Street_D3")
        t112("CatchBasin", "Trade_Amenity_08", (800, -950, -153.75), 6)
        t112("DrainBucket", "Trade_Domestic_08", (875, -965, -153.75), -15)
        t112("RepairTilesA", "Trade_Goods_42", (745, -1015, -154.53), -14)
        t112("RepairTilesB", "Trade_Goods_48", (675, -1005, -154.53), 19)
        t112("CedarSlats", "Trade_Goods_36", (710, -955, -154.49), 8)
        t112("MasonBasket", "Trade_Goods_31", (840, -1020, -153.98), -21)
        t112("UpperBasin", "Trade_Amenity_12", (-380, -480, -145.16), -4)
        t112("UpperTiles", "Trade_Goods_40", (-450, -420, -145.16), 12)
        t112("GutterMossA", "Trace_Wear_10", (795, -885, -152.87), 8)
        t112("GutterMossB", "Trace_Wear_24", (895, -900, -153.02), -6)
        t112("CurbSeepage", "Trace_Wear_10", (650, -940, -154.42), 14)
        t112("UpperRunoff", "Trace_Wear_24", (-340, -430, -145.21), 5)

    if "CONN_D3_107" in plan.rows:
        # Eastern lane-head drainage catch-basin, terracotta clay barrel tiles (Goods_42),
        # cedar shutter/shoring slats (Goods_36), bamboo drain conduits (Goods_46), and
        # channeled north/south curb-gutter moss traces strictly flanking the >= 200 cm clear lane.
        t107 = plan.site_items(3, "EastTerrace107", "CONN_D3_107", "Conn_MasonryRetain_12", "Street_D3")
        t107("CatchBasin", "Trade_Amenity_16", (120, -600, -156.73), 8)
        t107("RepairTilesA", "Trade_Goods_42", (-120, -600, -156.73), -11)
        t107("RepairTilesB", "Trade_Goods_36", (-120, -650, -157.45), 14)
        t107("DrainConduits", "Trade_Goods_46", (-120, -700, -158.18), -17)
        t107("DrainBucket", "Trade_Domestic_12", (120, -675, -157.82), 17)
        t107("NorthGutter", "Trace_Wear_10", (-120, -750, -158.96), 90)
        t107("SouthGutter", "Trace_Wear_24", (120, -740, -158.76), 90)
        t107("SouthMidGutter", "Trace_Wear_10", (120, -810, -159.83), 90)

    if "CONN_D3_108" in plan.rows:
        # North-rim catchment tub, terracotta clay repair tiles (Goods_42), bamboo drain
        # conduits (Goods_48), silt-clearing bucket, and west-toe hill-runoff moss traces.
        t108 = plan.site_items(3, "EastTerrace108", "CONN_D3_108", "Conn_MasonryRetain_12", "Street_D3")
        t108("CatchBasin", "Trade_Domestic_01", (-390, 125, -0.47), 11)
        t108("RepairTilesA", "Trade_Goods_42", (-295, 120, -0.62), -9)
        t108("RepairTilesB", "Trade_Goods_48", (-225, 122, -0.20), 15)
        t108("DrainBucket", "Trade_Domestic_16", (-140, 118, -0.16), -14)
        t108("ToeRunoffA", "Trace_Wear_10", (-345, 138, -0.11), 4)
        t108("ToeRunoffB", "Trace_Wear_24", (-175, 145, 0.75), -7)

    if "BLD_D3_018" in plan.rows:
        assay18 = plan.site_items(3, "Assay018Apron", "BLD_D3_018", "Kit_D3_03", "Street_D3")
        assay18("SweptEntry", "Trace_Wear_22", (0, -495, 1.34), 0)

    if "BLD_D3_019" in plan.rows:
        notary19 = plan.site_items(3, "Notary019Apron", "BLD_D3_019", "Kit_D3_04", "Street_D3")
        notary19("SweptEntry", "Trace_Wear_09", (0, -495, -1.89), 0)

    if "BLD_D3_020" in plan.rows:
        notary20 = plan.site_items(3, "Notary020Apron", "BLD_D3_020", "Kit_D3_05", "Street_D3")
        notary20("SweptEntry", "Trace_Wear_22", (0, -525, 1.00), 0)

    if "BLD_D3_047" in plan.rows:
        # Customs Annex apron: tied oiled-paper archive bundles (Goods_08), woven wicker hamper
        # (Goods_35), swept entry threshold stone (W09), and isolated side-curb runoff moss (W10).
        annex = plan.site_items(3, "AnnexApron", "BLD_D3_047", "Kit_D3_07", "Street_D3")
        annex("PaperBundles", "Trade_Goods_08", (275, -480, -1.07), 7)
        annex("TallyHamper", "Trade_Goods_35", (345, -470, -2.03), -14)
        annex("SweptEntry", "Trace_Wear_09", (0, -420, 0.50), 0)
        annex("GutterMoss", "Trace_Wear_10", (295, -455, -2.08), 12)

    if "BLD_D3_048" in plan.rows:
        broker = plan.site_items(3, "BrokerEastApron", "BLD_D3_048", "Kit_D3_05", "Street_D3")
        broker("Planter", "Trade_Garden_01", (-220, -520, -12.2), 4)
        broker("SamplePack", "Trade_Goods_17", (-280, -520, -12.14), -10)
        broker("SweptEntry", "Trace_Wear_22", (0, -520, -13.38), 0)
        broker("GutterMoss", "Trace_Wear_24", (250, -520, -14.79), 90)
    if "BLD_D3_048_Front" in plan.rows:
        front48 = plan.site_items(3, "BrokerFront", "BLD_D3_048_Front", "Storefront_FoldedShutter_01", dry=True)
        front48("GuildPlaque", "Trade_Sign_17", (45, 8, 311), 0)
        front48("EaveLantern", "Light_StreetLantern_05", (-76, 8, 311), 0)

    if "BLD_D3_049" in plan.rows:
        # BLD_D3_049 apron: bamboo urn, iron-bound charter strongbox, stacked fresh lighter
        # honey-cedar replacement shutter slats bound with hemp cord (Goods_36), swept entry
        # stone threshold (W09), and isolated curb-corner damp moss (W10) clear of dry joinery.
        notary = plan.site_items(3, "NotaryApron", "BLD_D3_049", "Kit_D3_03", "Street_D3")
        notary("BambooUrn", "Trade_Garden_01", (-225, -485, -1.97), -6)
        notary("CedarSlats", "Trade_Goods_36", (-158, -495, -2.79), -14)
        notary("CharterBox", "Trade_Freight_18", (225, -505, -2.74), 7)
        notary("SweptEntry", "Trace_Wear_09", (0, -485, -2.02), 0)
        notary("GutterMoss", "Trace_Wear_10", (290, -485, -2.02), 86)
    if "BLD_D3_049_Front" in plan.rows:
        # BLD_D3_049 dry open-storefront soffit: lighter honey-cedar maritime guild plaque (Sign_12,
        # nudged to y=2 clear of bamboo valance shadow) + warm eave lantern (StreetLantern_05),
        # plus dry intake serving ledge (Z=100) micro-detail centered in X in [-159.5, -136.5].
        front49 = plan.site_items(3, "NotaryFront", "BLD_D3_049_Front", "Storefront_ArcadeBay_01", dry=True)
        front49("CharterPlaque", "Trade_Sign_12", (42, 2, 311), 0)
        front49("EaveLantern", "Light_StreetLantern_05", (-76, 8, 311), 0)
        front49("IntakeCharter", "Trace_Document_04", (-148, -12, 100), 90)
        front49("IntakeWax", "Trace_Ceramic_17", (-148, 12, 100), -14)

    from . import rim_rooms

    rim_rooms.dress_aprons(plan)


def get_cycles_cameras():
    import shuangjin_common as sj

    def view(role, eye, target, lens=24.0):
        return dict(role=role, locationCm=tuple(eye), targetCm=tuple(target), lensMm=lens)

    a, p = math.radians(25.0), math.radians(-5.0)
    c10_eye = (12800, -18600, 910)
    c10_tgt = (
        round(c10_eye[0] + 1500 * math.cos(a) * math.cos(p), 1),
        round(c10_eye[1] + 1500 * math.sin(a) * math.cos(p), 1),
        round(c10_eye[2] + 1500 * math.sin(p), 1),
    )
    c49, y49 = (13200, -21400, 759), 272
    c48, y48 = (13200, -23600, 765), 268
    c47, y47 = (10800, -19600, 720), 88

    cams = {
        "C10_EastGuildRetainingTerrace": view("proof", c10_eye, c10_tgt),
        "EastGuildQuarterLane_Eastbound": view("approach", (9700, -20600, 885), (13200, -20600, 860)),
        "EastGuildQuarterLane_Westbound": view("reverse", (13450, -20600, 930), (10800, -20200, 860)),
        "NorthGuildRimWalk_Northbound": view("approach", (11800, -21000, 905), (12400, -23600, 885)),
        "EasternCivicLane_Southbound": view("reverse", (8460, -22650, 860), (9020, -20600, 855)),
        "Terrace_CONN112_Drainage": view("terrace", (13020, -18560, 900), (13450, -18150, 790), 26.0),
        "Terrace_CONN112_Tiles_1m": view("detail_1m", (13245, -18235, 832), (13375, -18135, 770), 30.0),
        "Terrace_CONN107_SCN36": view("terrace", (13350, -20420, 940), (13950, -20180, 875)),
        "Terrace_CONN108_NorthRim": view("terrace", (13650, -24480, 960), (14240, -24250, 895)),
        "BLD047_AnnexExterior_SCN35": view("approach", (11780, -19920, 900), (11260, -19680, 800)),
        "BLD047_AnnexDesk_1m": view(
            "detail_1m",
            sj.transform_cm((135, -135, 128), c47, y47),
            sj.transform_cm((212, -55, 86), c47, y47),
            30.0,
        ),
        "BLD048_BrokerCounter_1m": view(
            "detail_1m",
            sj.transform_cm((130, -295, 132), c48, y48),
            sj.transform_cm((192, -234, 102), c48, y48),
            30.0,
        ),
        "BLD049_FrontShutter_3m": view(
            "shutter_3m",
            sj.transform_cm((-60, -760, 210), c49, y49),
            sj.transform_cm((30, -400, 355), c49, y49),
            26.0,
        ),
        "BLD049_RoofAndUpper_6m": view(
            "roof_upper",
            sj.transform_cm((-70, -960, 235), c49, y49),
            sj.transform_cm((10, -390, 520), c49, y49),
            24.0,
        ),
        "STL032_NotaryStall": view("detail_2_3m", (11740, -23540, 895), (12080, -23540, 815), 26.0),
    }

    lot_frames = {
        "BLD_D3_018": ((9222, -22484, 701), 252, 280, 410),
        "BLD_D3_019": ((9728, -20929, 708), 252, 290, 420),
        "BLD_D3_020": ((9343, -18981, 703), 284, 460, 350),
        "BLD_D3_047": ((10800, -19600, 720), 88, 390, 390),
        "BLD_D3_048": ((13200, -23600, 765), 268, 460, 350),
        "BLD_D3_049": ((13200, -21400, 759), 272, 280, 410),
    }
    for bid, (center, yaw, hx, hy) in lot_frames.items():
        ent_eye = sj.transform_cm((-35, -hy - 260, 165), center, yaw)
        ent_tgt = sj.transform_cm((65, -hy + 220, 115), center, yaw)
        in_eye = sj.transform_cm((-min(90, hx - 120), -hy + 120, 165), center, yaw)
        in_tgt = sj.transform_cm((hx * 0.45, 70, 105), center, yaw)
        cams[f"{bid}_Entrance"] = view("entrance", ent_eye, ent_tgt)
        cams[f"{bid}_Inside"] = view("inside", in_eye, in_tgt, 21.0)

    # Z4_EastGuildQuarter 4-distance notarial counter study at BLD_D3_049 (0.5 / 1 / 2 / 3 m).
    study_tgt = sj.transform_cm((144, -258, 106), c49, y49)
    ray = (-0.72, -0.69, 0.30)
    norm = math.sqrt(sum(v * v for v in ray))
    for label, dist_cm in (("05m", 50), ("1m", 100), ("2m", 200), ("3m", 300)):
        eye = sj.transform_cm(
            (144 + dist_cm * ray[0] / norm, -258 + dist_cm * ray[1] / norm, 106 + dist_cm * ray[2] / norm),
            c49,
            y49,
        )
        cams[f"BLD049_Study_{label}"] = view(
            f"study_{label}",
            eye,
            study_tgt,
            32.0 if dist_cm <= 100 else 28.0,
        )
    return cams
