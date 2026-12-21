"""Z4_EastGuildQuarter — Eastern Notary/Archive Lanes & Retaining Terrace (DEC-153).

Owns 6 modular lots (BLD_D3_018..020, 047..049),
4 stalls (STL_D3_024..026, 032), and 6 scenes (SCN_D3_24..27, 35, 36).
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
    if code.startswith("F"):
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
        # Silver & metal assayer: brass balance scale, touchstone, silver ingot dish,
        # open assay ledger, all-drawer weight cabinet, lockbox console, rear vault chest.
        f0 = _ground(rooms, catalog, "F0", "F25", (196, -70), -90)
        f1 = _ground(rooms, catalog, "F1", "F26", (138, 46), 0)
        f3 = _ground(rooms, catalog, "F3", "F4", (210, 155), -90)
        f4 = _ground(rooms, catalog, "F4", "F35", (214, 296), -90)
        chest = _ground(rooms, catalog, "VaultChest", "F27", (-188, 240), 90)
        return [
            f0, f1, f3, f4, chest,
            _on_top(rooms, sj, f0, "Scale", "D28", (4, 18), "Functional"),
            _on_top(rooms, sj, f0, "AssayLedger", "B7", (-44, -18)),
            _on_top(rooms, sj, f0, "Touchstone", "M3", (48, -18)),
            _on_top(rooms, sj, f0, "IngotDish", "C11", (10, -20)),
            _on_top(rooms, sj, f0, "DeskWear", "W2", (-48, 18)),
            _on_top(rooms, sj, f4, "Strongbox", "D30", (-28, 0), "Functional"),
            _on_top(rooms, sj, f4, "AssayLamp", "D1", (32, 0), "Functional"),
            _on_top(rooms, sj, chest, "IngotBox", "D36", (-52, 0), "Functional"),
            _on_top(rooms, sj, chest, "AssayVol", "B5", (52, 0)),
            _ground(rooms, catalog, "FloorWear", "W12", (134, 150), 0, "Incidental"),
        ]
    f0 = _ground(rooms, catalog, "F0", "F31", (196, -70), -90)
    f1 = _ground(rooms, catalog, "F1", "F32", (136, 44), 0)
    f2 = _ground(rooms, catalog, "F2", "F33", (188, -252), -90)
    f3 = _ground(rooms, catalog, "F3", "F34", (210, 290), -90)
    return [
        f0, f1, f2, f3,
        _on_top(rooms, sj, f0, "WorkTools", "D28", (4, 18), "Functional"),
        _on_top(rooms, sj, f0, "LogBook", "B1", (-44, -18)),
        _on_top(rooms, sj, f0, "CordSpool", "P11", (48, -16)),
        _on_top(rooms, sj, f0, "WorkWear", "W16", (-52, 18)),
        _on_top(rooms, sj, f2, "SampleBox", "D36", (-54, 0), "Functional"),
        _on_top(rooms, sj, f2, "ClothWrap", "T4", (54, 0)),
        _ground(rooms, catalog, "Stock", "D31", (134, 296), 0, "Functional"),
    ]


def _notary_019(rooms, sj, space, catalog):
    if space["floor"] == 0:
        # Maritime contract notary: twin rolled contract scrolls, carved soapstone seal,
        # cinnabar wax dish, inkstone blotter, rolled-scroll pigeonholes, rear charter chest.
        f0 = _ground(rooms, catalog, "F0", "F37", (204, -76), -90)
        f1 = _ground(rooms, catalog, "F1", "F38", (136, 48), 0)
        f3 = _ground(rooms, catalog, "F3", "F40", (218, 152), -90)
        f4 = _ground(rooms, catalog, "F4", "F41", (222, 298), -90)
        chest = _ground(rooms, catalog, "CharterChest", "F39", (-198, 248), 90)
        return [
            f0, f1, f3, f4, chest,
            _on_top(rooms, sj, f0, "ContractA", "B2", (-48, 28)),
            _on_top(rooms, sj, f0, "ContractB", "B10", (-48, 12)),
            _on_top(rooms, sj, f0, "SealTray", "M7", (2, 24)),
            _on_top(rooms, sj, f0, "WaxDish", "C15", (44, 18)),
            _on_top(rooms, sj, f0, "InkBlotter", "D23", (-36, -20), "Functional"),
            _on_top(rooms, sj, f0, "DeedRegister", "B11", (36, -18)),
            _on_top(rooms, sj, f4, "ScrollRack", "D22", (-20, 0), "Functional"),
            _on_top(rooms, sj, f4, "NotaryLamp", "D1", (38, 0), "Functional"),
            _on_top(rooms, sj, chest, "SealChest", "D42", (-52, 0), "Functional"),
            _on_top(rooms, sj, chest, "BoundDeeds", "B17", (52, 0)),
            _ground(rooms, catalog, "FloorWear", "W14", (136, 152), 0, "Incidental"),
        ]
    f0 = _ground(rooms, catalog, "F0", "F19", (204, -76), -90)
    f1 = _ground(rooms, catalog, "F1", "F20", (136, 42), 0)
    f3 = _ground(rooms, catalog, "F3", "F22", (218, -264), -90)
    f4 = _ground(rooms, catalog, "F4", "F23", (222, 292), -90)
    return [
        f0, f1, f3, f4,
        _on_top(rooms, sj, f0, "DraftInk", "D23", (-36, 16), "Functional"),
        _on_top(rooms, sj, f0, "DraftCharter", "B15", (36, 14)),
        _on_top(rooms, sj, f0, "BrushRest", "P14", (-36, -20)),
        _on_top(rooms, sj, f0, "DeskWear", "W18", (34, -18)),
        _on_top(rooms, sj, f4, "ScrollHold", "D22", (-18, 0), "Functional"),
        _on_top(rooms, sj, f4, "TeaCup", "C1", (42, 0)),
        _ground(rooms, catalog, "Stock", "D37", (142, 296), 0, "Functional"),
    ]


def _notary_020(rooms, sj, space, catalog):
    if space["floor"] == 0:
        # Prosperous wide notary chamber: twin contract scrolls, seal tray, wax dish,
        # witness seat, bound-ledger & scroll cabinets, ink-landscape screen, rear vault.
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
            _on_top(rooms, sj, f0, "ContractA", "B6", (-46, 28)),
            _on_top(rooms, sj, f0, "ContractB", "B14", (-46, 12)),
            _on_top(rooms, sj, f0, "SealTray", "M11", (4, 24)),
            _on_top(rooms, sj, f0, "WaxDish", "C7", (44, 18)),
            _on_top(rooms, sj, f0, "InkBlotter", "D23", (-36, -20), "Functional"),
            _on_top(rooms, sj, f0, "OpenCharter", "B15", (36, -18)),
            _on_top(rooms, sj, f4, "ScrollRack", "D22", (-20, 0), "Functional"),
            _on_top(rooms, sj, f4, "DeskLamp", "D1", (38, 0), "Functional"),
            _on_top(rooms, sj, west_chest, "CharterBox", "D42", (-52, 0), "Functional"),
            _on_top(rooms, sj, west_chest, "BoundCompact", "B9", (52, 0)),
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
        _ground(rooms, catalog, "FloorWear", "W20", (200, -160), 0, "Incidental"),
    ]


def _annex_047(rooms, sj, space, catalog):
    if space["floor"] == 0:
        # CustomsAnnex registrar: wooden tax slips, cinnabar ink pad, bound ledgers,
        # brass desk lamp, dual archive/ledger cabinets, abacus console, rear charter chest.
        f0 = _ground(rooms, catalog, "F0", "F37", (212, -55), -90)
        f1 = _ground(rooms, catalog, "F1", "F38", (138, -55), 90)
        f3 = _ground(rooms, catalog, "F3", "F40", (316, -55), -90)
        ledger_cab = _ground(rooms, catalog, "LedgerCab", "F22", (318, 125), -90)
        f4 = _ground(rooms, catalog, "F4", "F41", (212, 320), 0)
        chest = _ground(rooms, catalog, "ArchiveChest", "F39", (-225, 296), 0)
        return [
            f0, f1, f3, ledger_cab, f4, chest,
            _on_top(rooms, sj, f0, "TaxSlips", "M7", (-48, 18)),
            _on_top(rooms, sj, f0, "CinnabarPad", "C15", (-12, 18)),
            _on_top(rooms, sj, f0, "BoundLedger", "B13", (38, 18)),
            _on_top(rooms, sj, f0, "OpenManifest", "B19", (-28, -18)),
            _on_top(rooms, sj, f0, "BrassLamp", "D1", (44, -14), "Functional"),
            _on_top(rooms, sj, f0, "InkWear", "W2", (10, -18)),
            _on_top(rooms, sj, f4, "Abacus", "D29", (-28, 0), "Functional"),
            _on_top(rooms, sj, f4, "TallyBox", "D30", (34, 0), "Functional"),
            _on_top(rooms, sj, chest, "AnnexLockbox", "D42", (-54, 0), "Functional"),
            _on_top(rooms, sj, chest, "FiledDockets", "B21", (54, 0)),
            _ground(rooms, catalog, "Stock", "D25", (312, 260), 0, "Functional"),
            _ground(rooms, catalog, "FloorWear", "W18", (150, 140), 0, "Incidental"),
        ]
    if space["floor"] == 1:
        f0 = _ground(rooms, catalog, "F0", "F19", (226, -60), -90)
        f1 = _ground(rooms, catalog, "F1", "F14", (142, -60), 90)
        f3 = _ground(rooms, catalog, "F3", "F16", (316, -60), -90)
        f5 = _ground(rooms, catalog, "F5", "F18", (250, 314), 0)
        return [
            f0, f1, f3, f5,
            _on_top(rooms, sj, f0, "TeaService", "D17", (-36, 12), "Functional"),
            _on_top(rooms, sj, f0, "ReviewLedger", "B11", (36, 12)),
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
        _on_top(rooms, sj, f0, "AuditRegister", "B23", (36, 10)),
        _on_top(rooms, sj, f0, "Twine", "P3", (36, -20)),
        _on_top(rooms, sj, f2, "CrateA", "D30", (-52, 0), "Functional"),
        _on_top(rooms, sj, f2, "CrateB", "D37", (52, 0), "Functional"),
        _ground(rooms, catalog, "Stock", "D31", (160, 290), 0, "Functional"),
    ]


def _broker_048(rooms, sj, space, lot, catalog):
    if space["floor"] == 0:
        # Maritime shipping broker open storefront: walnut counter (abacus, spread freight
        # manifest, ceramic sample bowls), inkstone return, negotiation desk with cargo
        # balance scale, tied-cargo shelves, bound-ledger backdrop, rear parcel workbench.
        counter = _ground(rooms, catalog, "Counter", "F29", (192, -234), 0)
        ret = _ground(rooms, catalog, "Return", "F23", (388, -145), -90)
        desk = _ground(rooms, catalog, "BrokerDesk", "F25", (264, 30), -90)
        st0 = _ground(rooms, catalog, "Stool0", "F26", (164, -10), 90)
        st1 = _ground(rooms, catalog, "Stool1", "F26", (164, 72), 90)
        shelves = _ground(rooms, catalog, "Shelves", "F28", (386, 120), -90)
        ledgers = _ground(rooms, catalog, "LedgerWall", "F22", (215, 276), 0)
        bench = _ground(rooms, catalog, "WorkBench", "F31", (-225, 260), 0)
        items = [
            counter, ret, desk, st0, st1, shelves, ledgers, bench,
            _on_top(rooms, sj, counter, "Abacus", "D29", (-29, 0), "Functional"),
            _on_top(rooms, sj, counter, "Manifest", "B11", (20, 4)),
            _on_top(rooms, sj, counter, "SampleBowlA", "C1", (48, -10)),
            _on_top(rooms, sj, counter, "SampleBowlB", "C9", (48, 8)),
            _on_top(rooms, sj, ret, "InkBrush", "D23", (-26, 0), "Functional"),
            _on_top(rooms, sj, ret, "SamplePlate", "C3", (24, 4)),
            _on_top(rooms, sj, ret, "SealWeight", "P5", (48, -10)),
            _on_top(rooms, sj, desk, "CargoScale", "D28", (0, 22), "Functional"),
            _on_top(rooms, sj, desk, "FreightBook", "B19", (-42, -16)),
            _on_top(rooms, sj, desk, "SampleJar", "D25", (46, -14), "Functional"),
            _on_top(rooms, sj, desk, "SampleCup", "C17", (4, -20)),
            _on_top(rooms, sj, bench, "ParcelBasket", "D26", (-38, 0), "Functional"),
            _on_top(rooms, sj, bench, "StrappedPack", "T4", (34, 4)),
            _on_top(rooms, sj, bench, "TwineSpool", "P7", (64, -22)),
            _on_top(rooms, sj, bench, "DeskWear", "W2", (14, -24)),
            _ground(rooms, catalog, "FloorChest", "D30", (-350, 265), 0, "Functional"),
            _ground(rooms, catalog, "FloorWear", "W16", (164, -140), 0, "Incidental"),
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
        _on_top(rooms, sj, f0, "AccountBook", "B7", (24, 10)),
        _on_top(rooms, sj, f0, "NightCup", "C1", (42, -20)),
        _ground(rooms, catalog, "Stock", "D25", (150, 260), 0, "Functional"),
        _ground(rooms, catalog, "FloorWear", "W21", (168, 20), 0, "Incidental"),
    ]


def _notary_courier_049(rooms, sj, space, lot, catalog):
    if space["floor"] == 0:
        # Z4_EastGuildQuarter hero study open storefront: notarial deed sealing counter
        # with twin rolled contracts, carved soapstone seal, warm cinnabar wax dish,
        # strapped archive satchel, hemp twine, adjacent bronze-latched dispatch chest,
        # rolled-scroll pigeonholes, ink blotter return, and rear courier workbench.
        counter = _ground(rooms, catalog, "Counter", "F29", (146, -248), -90)
        shelves = _ground(rooms, catalog, "Shelves", "F40", (208, -90), -90)
        chest = _ground(rooms, catalog, "DispatchChest", "F39", (188, 102), -90)
        rail = _ground(rooms, catalog, "RailConsole", "F41", (214, 286), -90)
        bench = _ground(rooms, catalog, "WorkBench", "F37", (-194, 240), 90)
        items = [
            counter, shelves, chest, rail, bench,
            _on_top(rooms, sj, counter, "ContractA", "B2", (40, -10)),
            _on_top(rooms, sj, counter, "ContractB", "B10", (38, 9)),
            _on_top(rooms, sj, counter, "SoapstoneSeal", "M7", (11, -12)),
            _on_top(rooms, sj, counter, "WaxDish", "C15", (2, 9)),
            _on_top(rooms, sj, counter, "ArchiveSatchel", "T8", (-38, 0)),
            _on_top(rooms, sj, counter, "TwineSpool", "P7", (-10, -13)),
            _on_top(rooms, sj, chest, "LatchLockbox", "D42", (-52, 0), "Functional"),
            _on_top(rooms, sj, chest, "CourierBundle", "T4", (52, 0)),
            _on_top(rooms, sj, rail, "InkBlotter", "D23", (-24, 0), "Functional"),
            _on_top(rooms, sj, rail, "DeedBook", "B7", (32, 0)),
            _on_top(rooms, sj, bench, "ParcelAbacus", "D29", (38, 0), "Functional"),
            _on_top(rooms, sj, bench, "OilPaperPack", "T12", (-40, 8)),
            _on_top(rooms, sj, bench, "BenchTwine", "P11", (-2, -20)),
            _on_top(rooms, sj, bench, "WaxShavings", "W13", (-36, -22)),
            _ground(rooms, catalog, "FloorWear", "W17", (134, -145), 0, "Incidental"),
        ]
        rooms.trade_lamp(lot, items)
        return items
    f0 = _ground(rooms, catalog, "F0", "F25", (196, -70), -90)
    f1 = _ground(rooms, catalog, "F1", "F14", (134, 44), 0)
    f2 = _ground(rooms, catalog, "F2", "F9", (188, -252), -90)
    f5 = _ground(rooms, catalog, "F5", "F42", (212, 286), -90)
    return [
        f0, f1, f2, f5,
        _on_top(rooms, sj, f0, "SupperTray", "D17", (-36, 12), "Functional"),
        _on_top(rooms, sj, f0, "RouteChart", "B19", (36, 10)),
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
    lots = set(Z4_LOTS)
    return {s["id"]: _east_room for s in layout["Spaces"] if s["buildingId"] in lots}


_STALLS = {
    24: {
        "recipe": "NestPorcelainInStraw S10 G23",
        "back_stock": "F16",
        "place_settings": {
            "S10": (("G52", -51, 3, 6), ("C1", 4, 16, 0), ("C9", -3, -16, 17), ("G49", 52, -12, -8)),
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
            "A10": (("O4", -30, 10, -8), ("I3", 2, -12, 12), ("I5", 32, 8, -6), ("C1", -24, -15, 0)),
        },
    },
    32: {
        # Compact archive hamper seated directly behind STL_D3_032 on flat rim (err <= 0.82 cm).
        "recipe": "StampNotaryArchiveSeals S35 G33 G15",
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
            "A13": (("O16", -50, 5, 7), ("I13", -26, -7, 6), ("G18", 9, 0, 0), ("O2", 51, 2, -13)),
        },
    },
    26: {
        "recipe": "D3SteepRimCourierTea P11 A14 P12",
        "place_settings": {
            "A14": (("C10", -32, 10, 5), ("M7", 2, -10, -8), ("H2", 34, 12, 0), ("O4", 30, -14, 11)),
        },
    },
    27: {
        "recipe": "D3AirGuildClerkSashes D6 A17 D7 P13",
        "place_settings": {
            "A17": (("T8", -44, 0, -6), ("I14", 6, -10, 8), ("O6", 46, 6, -11)),
        },
    },
    35: {
        # Seated on dead-flat 729 cm apron immediately beside BLD_D3_047 CustomsAnnex.
        "pitch": (11480, -19920, 90),
        "recipe": "D3ArchiveCustomsAnnexBoxes F22 A5 F14",
        "place_settings": {
            "A5": (("O14", -38, 4, -7), ("O2", 2, -6, 9), ("I5", 34, 5, -11), ("C1", 56, -8, 0)),
        },
    },
    36: {
        # Seated on ARCH-003 cut stone bed (836.0 cm) for East Terrace shutter & drain-tile joinery.
        "recipe": "D3JoinEastTerraceShutters F15 A6 D8",
        "place_settings": {
            "A6": (("O18", -22, 12, -8), ("I16", 6, -12, 11), ("I4", 30, 10, -7), ("C2", -28, -12, 0)),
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
    """Retaining-terrace catch-basins, stacked repair tiles along CONN_D3_107/108/112, and shopfront aprons."""
    if "CONN_D3_112" in plan.rows:
        # Southern retaining-terrace drainage & stacked repair tiles visible in C10_EastGuildRetainingTerrace,
        # plus upper stepped-ramp drainage basin at the north end of CONN_D3_112.
        t112 = plan.site_items(3, "EastTerrace112", "CONN_D3_112", "Conn_MasonryRetain_12", "Street_D3")
        t112("CatchBasin", "Trade_Amenity_08", (800, -950, -153.7), 6)
        t112("RepairTilesA", "Trade_Goods_12", (720, -950, -154.1), -8)
        t112("RepairTilesB", "Trade_Goods_30", (665, -950, -154.3), 14)
        t112("DrainBucket", "Trade_Domestic_08", (885, -950, -153.5), -15)
        t112("RepairCrate", "Trade_Freight_06", (760, -1040, -154.3), 4)
        t112("UpperBasin", "Trade_Amenity_12", (-380, -480, -145.16), -4)
        t112("UpperTiles", "Trade_Goods_24", (-450, -420, -145.16), 12)

    if "CONN_D3_107" in plan.rows:
        # Eastern lane-head drainage catch-basin & stacked barrel-tiles at foot of CONN_D3_107
        # (flanking the lane terminus with >= 200 cm central clear walkway).
        t107 = plan.site_items(3, "EastTerrace107", "CONN_D3_107", "Conn_MasonryRetain_12", "Street_D3")
        t107("CatchBasin", "Trade_Amenity_16", (120, -600, -156.73), 8)
        t107("RepairTilesA", "Trade_Goods_06", (-120, -600, -156.73), -11)
        t107("RepairTilesB", "Trade_Goods_36", (-120, -645, -157.3), 9)
        t107("DrainBucket", "Trade_Domestic_12", (120, -675, -157.7), 17)

    if "CONN_D3_108" in plan.rows:
        # North-rim catchment tub, stacked repair tiles & silt-clearing bucket at CONN_D3_108 west toe.
        t108 = plan.site_items(3, "EastTerrace108", "CONN_D3_108", "Conn_MasonryRetain_12", "Street_D3")
        t108("CatchBasin", "Trade_Domestic_01", (-390, 125, -0.5), 11)
        t108("RepairTilesA", "Trade_Goods_18", (-295, 120, -0.45), -9)
        t108("RepairTilesB", "Trade_Goods_12", (-230, 122, -0.3), 13)
        t108("DrainBucket", "Trade_Domestic_16", (-140, 118, -0.4), -14)

    if "BLD_D3_047" in plan.rows:
        annex = plan.site_items(3, "AnnexApron", "BLD_D3_047", "Kit_D3_07", "Street_D3")
        annex("DispatchCrate", "Trade_Freight_10", (275, -480, -1.07), 5)
        annex("TallyHamper", "Trade_Goods_15", (345, -470, -2.03), -12)

    if "BLD_D3_048" in plan.rows:
        broker = plan.site_items(3, "BrokerEastApron", "BLD_D3_048", "Kit_D3_05", "Street_D3")
        broker("Planter", "Trade_Garden_01", (-220, -520, -12.2), 4)
        broker("SamplePack", "Trade_Goods_17", (-280, -520, -12.14), -10)

    if "BLD_D3_049" in plan.rows:
        notary = plan.site_items(3, "NotaryApron", "BLD_D3_049", "Kit_D3_03", "Street_D3")
        notary("BambooUrn", "Trade_Garden_01", (-220, -480, -2.0), -6)
        notary("CharterBox", "Trade_Freight_18", (215, -500, -2.62), 7)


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
    cams = {
        "C10_EastGuildRetainingTerrace": view("proof", c10_eye, c10_tgt),
        "EastGuildQuarterLane_Eastbound": view("approach", (9700, -20600, 885), (13200, -20600, 860)),
        "EastGuildQuarterLane_Westbound": view("reverse", (13450, -20600, 930), (10800, -20200, 860)),
        "NorthGuildRimWalk_Northbound": view("approach", (11800, -21000, 905), (12400, -23600, 885)),
        "EasternCivicLane_Southbound": view("reverse", (8460, -22650, 860), (9020, -20600, 855)),
        "Terrace_CONN112_Drainage": view("terrace", (13020, -18560, 900), (13450, -18150, 790), 26.0),
        "Terrace_CONN107_SCN36": view("terrace", (13350, -20420, 940), (13950, -20180, 875)),
        "Terrace_CONN108_NorthRim": view("terrace", (13650, -24480, 960), (14240, -24250, 895)),
        "BLD047_AnnexExterior_SCN35": view("approach", (11780, -19920, 900), (11260, -19680, 800)),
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
    c49, y49 = (13200, -21400, 759), 272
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
